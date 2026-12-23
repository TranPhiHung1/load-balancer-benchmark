# Chẩn đoán Envoy 200 VUs

Dữ liệu riêng, không gộp vào REST Matrix chính thức. Ghi log, đọc admin và tái tạo container có thể ảnh hưởng hiệu năng. Hai lỗi cũ chưa xác định nguyên nhân. Ubuntu và Windows dùng chung laptop.

## Chuẩn bị từ thư mục gốc trong PowerShell

Đặt LB_WINDOWS_IP và LB_SSH_HOST theo [README](../README.md).

~~~powershell
python -B benchmark/envoy_diagnostic.py check
python -B benchmark/test_envoy_diagnostic.py -v
~~~

Check dùng image hiện tại với --network none và mount chỉ đọc, kiểm tra cấu hình, k6 qua SSH và một GET /api. Test dùng một Envoy tạm không có mạng ngoài, tạo một 503 do không có backend trong môi trường test. Test k6 thay GET bằng đối tượng giả trong bộ nhớ. Không dùng kết quả test làm minh chứng lỗi thực tế.

## Chỉ sau khi được chấp thuận

Dành cửa sổ bảo trì, ngừng lưu lượng khác. Việc tái tạo ngắt kết nối Envoy trên cả 8082, 8442 và 9442, mất bộ đếm và log nội bộ container cũ. Nếu cần giữ log cũ, xuất docker logs trước. Giữ nguyên image, không pull hoặc build. Kiểm tra mã thoát từng lệnh, nếu có lỗi dừng và khôi phục. Chỉ dùng hai file Compose trong bước bật chẩn đoán.

~~~powershell
docker compose -f docker-compose.yml -f benchmark/compose.diagnostic.yaml up -d --no-deps --force-recreate --no-build --pull never envoy
docker compose -f docker-compose.yml ps envoy
python -B benchmark/envoy_diagnostic.py check
~~~

Admin chỉ bind 127.0.0.1:9901 bên trong container. Không publish cổng, không port forward. Script đọc /stats?type=Counters qua docker exec. Lệnh dưới đây mới chạy tải cao, kiểm tra lại SHA256 bản mount, admin và log trước khi chạy.

~~~powershell
python -B benchmark/envoy_diagnostic.py run
~~~

Mỗi vòng gồm 5 giây warm-up và 30 giây đo ở 200 VUs. Nghỉ 10 giây giữa các vòng, cộng thời gian thu thập dữ liệu và SSH. Ctrl+C dừng công cụ, không khôi phục dịch vụ tự động. Chờ hoàn tất sao chép. Nếu thiếu log, sao lưu /tmp/envoy-diagnostic.jsonl qua docker cp vào đường dẫn mới trước khi tái tạo.

## Khôi phục kể cả khi chạy lỗi

~~~powershell
docker compose -f docker-compose.yml up -d --no-deps --force-recreate --no-build --pull never envoy
docker exec envoy-lb sha256sum /etc/envoy/envoy.yaml
Get-FileHash envoy/envoy.yaml
ssh -oBatchMode=yes $env:LB_SSH_HOST "curl -sS -o /dev/null -w '%{http_code}' http://$($env:LB_WINDOWS_IP):8082/api"
~~~

Hai hash phải trùng 539fe69c617e5102a5677c771f6694d2ceef61d536dfe063ac3729b96ef405de và HTTP phải trả 200. Nếu chưa sẵn sàng, kiểm tra docker logs envoy-lb và thử lại GET. Không dùng compose down.

## Đọc minh chứng

Windows lưu benchmark/results/envoy-diagnostic/<RUN-ID>/, Ubuntu giữ ~/load-balancer-benchmark/envoy-diagnostic/<RUN-ID>/ cho tệp phía client. Worker dùng tên rest-api.js trong thư mục mới cho bản sao envoy-diagnostic.js. Không chạm scripts/rest-api.js. Xem metadata, runs, groups và report.md. COMPLETE cho biết đã chạy hết, từng status.json mới cho biết lỗi. warm-* tách riêng. Cách đo CPU/RAM như REST_MATRIX.md.

- errors.jsonl giải mã sự kiện DIAG_EVENT trong execution.log. Thời điểm UTC khi nhận kết quả, duration_ms của k6, timings, VU, iteration, status, error, error_code, body tối đa 1024 đơn vị UTF-16. Bảo vệ dữ liệu phản hồi khi chia sẻ. Status 0 có thể không có phản hồi HTTP. Giữ log gốc để đối chiếu.
- envoy.jsonl lấy phần mới của access log HTTP cho mã khác 200 hoặc có response flag. Có thể trống nếu lỗi không tới Envoy. Timestamp Envoy là lúc bắt đầu. Không thêm header vào request. Request ID có thể không trả về client. Đối chiếu đồng hồ, khoảng thời gian và mã lỗi, không mặc định ghép một-một.
- before.json, after.json và delta.json chứa mọi counter. Xem http.ingress_http.downstream_rq_5xx, cluster.backend_cluster.upstream_rq_5xx, upstream_cx_connect_fail, upstream_rq_timeout và các reset/overflow. null khi thiếu một đầu. Kiểm tra counter_reset trong capture.json. Cửa sổ bao gồm SSH và sao chép, log chờ thêm 2 giây để flush. Lưu lượng khác và chính truy vấn admin có thể tăng một số counter. Không dùng delta đơn lẻ để quy nguyên nhân.
