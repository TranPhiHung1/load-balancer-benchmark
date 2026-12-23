# Dashboard LB Lab · hướng dẫn bảo vệ và minh chứng Word

## Mở Dashboard

Từ PowerShell ở thư mục gốc đồ án, dùng Node.js 20 trở lên. Nếu Dashboard đã chạy thì mở URL ngay. Máy chủ chỉ lắng nghe trên 127.0.0.1.

~~~powershell
npm.cmd --prefix dashboard start
~~~

- [Tổng quan](http://127.0.0.1:5173/#/) và [Demo trực tiếp](http://127.0.0.1:5173/#/demo).
- [Benchmark cũ](http://127.0.0.1:5173/#/benchmark) có trạng thái dịch vụ và điều khiển k6. Khi trình bày số liệu đã chốt, mở **Kết quả**.
- [Single-Client 200 VUs](http://127.0.0.1:5173/#/archive?view=single&vus=200) · [Multi-Client 200 VUs](http://127.0.0.1:5173/#/archive?view=multi&vus=200) · [WRR Data Integrity](http://127.0.0.1:5173/#/archive?view=wrr).
- Bấm 10, 50, 100 hoặc 200 VUs. Chuyển Single/Multi giữ mức tải. Mỗi lựa chọn có 9 lượt, cuối trang có tổng 36 lượt. Biểu đồ tự đổi thang theo lựa chọn, nên so sánh giá trị ghi trên thanh.

Trang Kết quả chỉ đọc tệp qua GET /api/archive. Có thể xem khi cụm WRR đã dừng. Ngày trên tab là ngày thực nghiệm. Các phần Demo trực tiếp và kiểm tra trạng thái dịch vụ cần Docker. Không cần chạy k6 hay wrr_run.py để trình bày kết quả.

## Khởi động Docker khi cần demo trực tiếp

Mở Docker Desktop. Nếu các container vẫn đang chạy, chỉ cần kiểm tra bằng `docker ps`. Với các container đã tạo nhưng đang dừng, chạy từ thư mục gốc.

~~~powershell
docker compose start
docker start wrr-integrity-redis-1
docker start wrr-integrity-backend-1-1 wrr-integrity-backend-2-1
docker start wrr-integrity-nginx-1 wrr-integrity-haproxy-1 wrr-integrity-envoy-1
docker exec wrr-integrity-redis-1 redis-cli ping
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
~~~

Nếu chưa có container, dùng lệnh sau. WRR mặc định dùng loopback. Nếu cần truy cập từ Ubuntu, đặt LB_WINDOWS_IP và LB_SSH_HOST theo [README](../../README.md) trước khi khởi tạo. Khi đổi mạng có thể dùng trang dữ liệu đã lưu.

~~~powershell
docker compose up -d --build
$env:BASE1=docker inspect -f '{{.Config.Image}}' backend-1
$env:BASE2=docker inspect -f '{{.Config.Image}}' backend-2
$env:WRR_TOKEN=[guid]::NewGuid().ToString('N')
docker compose -f compose.wrr.yaml up -d --build
~~~

Cụm gốc dùng 8080–8082. Cụm WRR riêng dùng 18080–18082 và 13001–13002. Redis chỉ nằm trong mạng Docker. Có thể kiểm tra số bản ghi trong volume của phiên đã chốt bằng lệnh đọc sau, nếu volume còn trên máy.

~~~powershell
foreach ($lb in 'nginx','haproxy','envoy') {
    docker exec wrr-integrity-redis-1 redis-cli HLEN "wrr:20261223T101705Z-39250d5252a545aebd382e4b0be3ef52:$lb"
}
~~~

## Danh sách hình và sơ đồ cho Word

Ưu tiên ảnh sáng khi in. Ảnh màn hình từ Edge ở 1366 × 768, các bảng dài được chụp riêng. Dùng bản tối thay cho bản sáng khi trình chiếu nếu cần.

| Tệp | Chú thích đề xuất |
|---|---|
| [06-single.png](06-single.png) | Hình 1. So sánh ba LB ở 200 VUs từ Ubuntu VMware |
| [02-multi-light.png](02-multi-light.png) hoặc [01-multi-dark.png](01-multi-dark.png) | Hình 2. Throughput và độ trễ khi chia tải 100 + 100 VUs |
| [03-percentiles.png](03-percentiles.png) | Hình 3. P95, P99 và P99.9 từng client ở 200 VUs |
| [04-resources.png](04-resources.png) | Phụ lục. CPU và RAM của máy, VM, k6 và container ở 200 VUs |
| [05-runs.png](05-runs.png) | Phụ lục. Cả 9 lượt giai đoạn C, gồm WARN và FAILED |
| [10-flow.png](10-flow.png) | Sơ đồ 1. Ubuntu → WRR 3:1 → hai backend Node.js → Redis chung |
| [11-wrr-demo-vi.png](11-wrr-demo-vi.png) | Demo Nginx WRR, 15/20 và 5/20 request, giao diện tối |
| [12-wrr-demo-en.png](12-wrr-demo-en.png) | Sơ đồ Redis và kết quả lưu trước khi gửi request, giao diện sáng |

Khi trình bày hình 11, chỉ vào hai bộ đếm để giải thích tỷ lệ 3:1. Mỗi request mang trọn payload. Hai mũi tên tĩnh mô tả cách hai backend dùng chung Redis. Nhấn **Xem chi tiết kiểm chứng toàn vẹn dữ liệu** để mở kết quả đã lưu của 12.000 request ghi/đọc.
| [07-wrr.png](07-wrr.png) | Hình 4. Tỷ lệ ghi và đọc quan sát trên Nginx, HAProxy, Envoy |
| [08-integrity.png](08-integrity.png) | Hình 5. Đối chiếu 3.000 ID, nội dung và SHA-256 |
| [09-control.png](09-control.png) | Hình 6. Đọc tại backend thứ hai khi lưu riêng và khi dùng Redis |

## Bảng số liệu nên đưa vào Word

Nguồn [ma trận chính thức](../../benchmark/results/multi-client/tong-hop-20261223T090952Z-589e9e8e6b2142649dd623f332e5eeb6/) và [WRR](../../benchmark/results/wrr-integrity/20261223T101705Z-39250d5252a545aebd382e4b0be3ef52/).

1. Bảng tổng lượt, request, HTTP 200, lỗi và trạng thái từ totals.csv. ABC đã gồm A, B, C.
2. Bảng RPS và latency trung bình ± SD theo LB và mức tải từ comparison.csv của ma trận. Single đo 20/12, Multi đo 23/12. Windows, VM và Docker dùng chung laptop. Cách ước tính thời gian đo khác nhau, nên chỉ mô tả chênh lệch quan sát.
3. Bảng phân vị từng client từ clients.csv và P95 Single từ single_runs.csv. Không gộp phân vị giữa hai client. Single không có P99 và P99.9.
4. Bảng tài nguyên từ resources.csv và đồng bộ từ summary.csv của ma trận.
5. Bảng phân phối WRR kỳ vọng và thực tế từ comparison.csv của WRR. Số đọc chéo qua LB là 1.038 trong 3.000 lần đọc qua LB.
6. Bảng toàn vẹn từ summary.csv của WRR và đối chứng từ test.jsonl. 12.000 request gồm 3.000 ghi, 3.000 đọc qua LB và 6.000 đọc trực tiếp. Redis đơn lẻ chưa có HA.

## Kiểm thử

Chạy `npm.cmd --prefix dashboard test`. Dashboard phục vụ trực tiếp HTML, CSS và JavaScript, package.json không có script build. Đã kiểm tra các trang cũ, chọn chủ đề lý thuyết, bộ chọn LB và workload, 8 tổ hợp Single/Multi, tab WRR, sáng/tối và chuyển ngôn ngữ bằng Edge. Không khởi động benchmark hay thao tác phá hủy dữ liệu khi kiểm tra giao diện.
