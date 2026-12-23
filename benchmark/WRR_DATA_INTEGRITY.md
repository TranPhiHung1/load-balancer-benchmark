# Kiểm chứng tính toàn vẹn dữ liệu với Weighted Round Robin 3:1

Ngày 23/12/2026 · RUN-ID `20261223T101705Z-39250d5252a545aebd382e4b0be3ef52`

**Kết quả đạt trên Nginx, HAProxy và Envoy.** Cả 3.000 bản ghi đều khớp dữ liệu gốc khi đọc qua bộ cân bằng tải (LB) và khi đọc trực tiếp từ từng backend. WRR chọn backend xử lý từng request. Tỷ lệ 3:1 mô tả số request được chuyển đến hai backend. Mỗi request ghi mang nguyên payload và mỗi lần đọc thành công trả nguyên payload.

## 1. Hệ thống và phạm vi

Ubuntu VMware chạy Python 3.14.4 qua SSH với 10 worker. Windows chạy Docker Compose. Dự án riêng `wrr-integrity` sử dụng cấu hình LB hiện có, hai image Node.js gốc làm nền và một Redis 7 dùng chung. Hai backend tham gia mạng nội bộ store. Redis chỉ tham gia store, không xuất cổng ra Windows. AOF ghi vào volume riêng records. Không thay đổi các cổng hoặc dữ liệu ma trận hiệu năng.

| LB | Cổng thử nghiệm | Cấu hình trên đường dẫn /api/wrr | Trọng số B1 và B2 |
|---|---:|---|---|
| Nginx | 18080 | upstream weighted_backends, mặc định round robin | 3 và 1 |
| HAProxy | 18081 | weighted_backends, balance roundrobin | 3 và 1 |
| Envoy | 18082 | weighted_backend_cluster, ROUND_ROBIN, load_balancing_weight | 3 và 1 |

Ba LB chuyển tiếp /api/wrr đến /api trên Node.js. Tham số integrity kích hoạt chức năng thử nghiệm khi có WRR_TOKEN. GET /api và GET /api/wrr thông thường vẫn giữ phản hồi cũ. Token thử nghiệm được truyền qua đầu vào SSH đến client. Kết nối REST dùng HTTP trong LAN thử nghiệm, không dùng cho dữ liệu nhạy cảm.

## 2. Cách kiểm tra

1. Với từng LB, client tạo 1.000 ID gồm RUN-ID, tên LB và số thứ tự 0001–1000. Payload UTF-8 gồm ID, chuỗi tiếng Việt và emoji lặp 16 lần, ký tự xuống dòng và dấu kết thúc END. Client POST JSON chứa payload tới `/api/wrr?integrity=shared&run=<RUN-ID>&lb=<LB>&id=<ID>`. Không tự gửi lại khi lỗi.
2. Backend tính SHA-256 trên chuỗi UTF-8 và ghi nguyên bản ghi gồm run, lb, id, payload, sha256, writer. Redis dùng khóa hash `wrr:<RUN-ID>:<LB>`, mỗi ID là một trường. HSETNX ngăn ghi đè ID cũ. Ghi mới trả 201, trùng trả 409.
3. Sau khi hoàn thành ghi, client GET cùng URL cho toàn bộ 1.000 ID. Backend đọc bằng HGET và thêm reader để xác định backend thực tế. Client so sánh namespace, ID, writer, nội dung đầy đủ và SHA-256 tự tính lại từ payload trả về với bản gốc và giá trị lưu trên server.
4. Client đọc lại từng ID trực tiếp từ B1 qua 13001 và B2 qua 13002, đường dẫn /api với cùng tham số. Mỗi bản ghi có đúng một lần đọc trực tiếp từ backend khác bên ghi. Các lượt trực tiếp không tham gia tỷ lệ WRR.
5. Đối chiếu HLEN, HKEYS và ảnh chụp HGETALL với tập ID dự kiến. Chương trình audit.py dựng lại payload, tính lại SHA-256 và đối chiếu cả 12.000 phản hồi với bản ghi Redis. Phép thử chức năng có namespace riêng mang hậu tố -test.

## 3. Phân phối request

Mỗi cặp số dưới đây theo thứ tự B1 / B2. Độ lệch tính bằng tỷ lệ B1 quan sát trừ 75%, đơn vị điểm phần trăm.

| LB | Ghi B1 / B2 | Tỷ lệ ghi | Lệch B1 | Đọc qua LB B1 / B2 | Tỷ lệ đọc | Lệch B1 |
|---|---:|---:|---:|---:|---:|---:|
| Nginx | 750 / 250 | 75,0% / 25,0% | 0 | 750 / 250 | 75,0% / 25,0% | 0 |
| HAProxy | 751 / 249 | 75,1% / 24,9% | +0,1 | 750 / 250 | 75,0% / 25,0% | 0 |
| Envoy | 750 / 250 | 75,0% / 25,0% | 0 | 749 / 251 | 74,9% / 25,1% | −0,1 |

Tỷ lệ phân phối gần mục tiêu 75% / 25%. HAProxy khi ghi và Envoy khi đọc lệch một request so với 750/250. Các luồng đồng thời, trạng thái lập lịch tại biên cửa sổ đo và việc phục vụ nhiều kết nối có thể ảnh hưởng số đếm trong một mẫu hữu hạn. Thực nghiệm không truy vết trạng thái bộ lập lịch nên chưa xác định nguyên nhân cụ thể. Số đếm dựa trên backend trả lời thành công, không đếm lần thử nội bộ của proxy.

## 4. Tính toàn vẹn và đọc chéo

| LB | ID duy nhất trong Redis | Đọc đúng qua LB | Trong đó reader khác writer | Đọc đúng trực tiếp B1 | Đọc đúng trực tiếp B2 | Đọc chéo trực tiếp đúng | Toàn vẹn |
|---|---:|---:|---:|---:|---:|---:|---:|
| Nginx | 1.000 | 1.000 | 302 | 1.000 | 1.000 | 1.000 | 100% |
| HAProxy | 1.000 | 1.000 | 359 | 1.000 | 1.000 | 1.000 | 100% |
| Envoy | 1.000 | 1.000 | 377 | 1.000 | 1.000 | 1.000 | 100% |
| **Tổng** | **3.000** | **3.000** | **1.038** | **3.000** | **3.000** | **3.000** | **100%** |

Tỷ lệ toàn vẹn là số ID vượt qua kiểm tra ghi, đọc qua LB và đọc trực tiếp từ cả hai backend chia cho số ID dự kiến. 1.038/3.000 lượt đọc qua LB (34,6%) do backend khác bên ghi thực hiện. Đây là tập con của các lượt đọc qua LB. Đọc trực tiếp đảm bảo kiểm tra chéo cho cả 3.000 ID, kể cả khi LB chọn lại backend ghi.

| LB | Thiếu | Trùng | Sai ID | Sai payload | Sai checksum | Lỗi HTTP | Lỗi truyền tải |
|---|---:|---:|---:|---:|---:|---:|---:|
| Nginx | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| HAProxy | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Envoy | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

Tổng cộng 3.000 POST trả 201, 3.000 GET qua LB và 6.000 GET trực tiếp trả 200. Không có ID ngoài tập dự kiến. Phép thử kiểm chứng payload ở tầng ứng dụng, không đánh giá cách TCP chia gói.

## 5. Đối chứng và giới hạn

Trong kiểm thử chức năng, mỗi LB ghi một bản ghi vào bộ nhớ riêng của tiến trình Node.js với integrity=local. Cả ba lần đều ghi qua B1. B1 đọc lại đúng (200), B2 không tìm thấy (404). Khi dùng Redis chung, cả B1 và B2 đọc đúng. Ghi trùng trong Redis bị từ chối (409), đọc ID chưa tồn tại trả 404. Các phản hồi dự kiến này được lưu trong test.jsonl và không tính vào số lỗi chính thức.

Kết quả cho thấy WRR phân phối yêu cầu, còn Redis chung giúp hai backend nhìn thấy cùng bản ghi sau khi ghi thành công. Phạm vi kiểm chứng là ghi mới và đọc lại sau khi hoàn thành pha ghi. Chưa kiểm tra cập nhật đồng thời, mất mạng, mất điện hay phục hồi sau sự cố. Redis đơn lẻ vẫn là điểm lỗi chung. AOF và volume không đảm bảo HA hoặc tính bền vững trong mọi sự cố. SHA-256 ở đây dùng để phát hiện sai lệch nội dung trong phạm vi thử nghiệm.

## 6. Hậu kiểm

- tools/verify.cjs xác nhận REST, HTTP/2 với ALPN h2 và gRPC trên cả ba LB gốc. gRPC nhận phản hồi từ cả hai backend.
- Từ Ubuntu, mỗi đường dẫn /api, /api/wrr, /api/least và /api/iphash được gọi 12 lần trên từng LB gốc và từng LB cô lập. Cả 288 phản hồi đúng HTTP 200 và JSON. IP hash giữ một backend cho cùng IP trên từng LB. Đây là kiểm tra hoạt động tuyến, chưa chứng minh lựa chọn least connections trong điều kiện tải mất cân bằng.
- Với 12 kết nối riêng, WRR Envoy gốc có mẫu 6/6. Kiểm tra thêm 100 GET tuần tự trên kết nối tái sử dụng ở mỗi LB gốc đều ghi nhận 75/25. Không đưa các yêu cầu hậu kiểm vào bảng thực nghiệm.

## 7. Minh chứng và lệnh tái lập

Thư mục [minh chứng](results/wrr-integrity/20261223T101705Z-39250d5252a545aebd382e4b0be3ef52/) chứa cấu hình và mã nguồn trong config, commands.log, containers.txt, test.log, test.jsonl, run.log, run.jsonl, redis.json, ba ảnh chụp Redis, audit.py, audit.log, protocols.log, routes.log và wrr_route.log. Bảng comparison và summary có cả CSV và JSON. Bản Ubuntu nằm tại ~/load-balancer-benchmark/wrr-integrity/20261223T101705Z-39250d5252a545aebd382e4b0be3ef52/.

Lệnh từ gốc dự án trên Windows, yêu cầu năm container gốc đang chạy, SSH BatchMode đến Ubuntu và hai biến LB_WINDOWS_IP, LB_SSH_HOST theo [README](../README.md). Lệnh khởi tạo dùng token ngẫu nhiên. Mỗi lần chạy wrr_run.py tạo RUN-ID mới. Không cần khởi tạo lại cụm đang chạy để kiểm tra minh chứng.

~~~powershell
$env:BASE1=docker inspect -f '{{.Config.Image}}' backend-1
$env:BASE2=docker inspect -f '{{.Config.Image}}' backend-2
$env:WRR_TOKEN=[guid]::NewGuid().ToString('N')
docker compose -f compose.wrr.yaml up -d --build
python -B benchmark/wrr_run.py
node tools/verify.cjs
~~~

Kiểm tra ngoại tuyến bộ kết quả đã lưu bằng lệnh sau.

~~~powershell
python -B benchmark/results/wrr-integrity/20261223T101705Z-39250d5252a545aebd382e4b0be3ef52/audit.py
~~~
