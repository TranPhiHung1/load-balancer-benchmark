# Multi-Client REST

Windows và Ubuntu VMware là hai môi trường sinh tải chung laptop vật lý với Docker Server. Windows truy cập IP LAN của chính host, Ubuntu qua mạng bridged. Đường truyền khác nhau và CPU, RAM chia sẻ. Không suy ra tác động riêng của số máy vật lý, số IP mà LB nhìn thấy hoặc giới hạn LB. Theo dõi tải khác trên laptop. Ghi nhận Windows CPU/RAM toàn hệ thống, không quy toàn bộ cho k6.

## Chạy từ PowerShell tại gốc repo

Đặt LB_WINDOWS_IP và LB_SSH_HOST theo [README](../README.md) khi kết nối lab.

~~~powershell
python -B benchmark/multi_client.py plan
python -B benchmark/test_multi_client.py -v
python -B benchmark/multi_client.py check
~~~

Plan là mặc định, chỉ in lịch. Check yêu cầu Python, k6, Docker, curl.exe, Git và OpenSSH với khóa đã nạp, host key đã xác thực. Check lấy metadata, gửi GET kiểm tra tới ba LB và trực tiếp hai backend từ mỗi máy, kiểm tra payload, chuyển script qua SCP và gọi k6 inspect ở cả hai phía. Không chạy tải. Không mở cổng hay sửa dịch vụ.

Chỉ sau xác nhận pilot, chạy lệnh sau một lần.

~~~powershell
python -B benchmark/multi_client.py pilot
~~~

Pilot gồm Nginx 8080, 5 VUs Windows và 5 VUs Ubuntu, warm-up 5 giây riêng và một lượt 10 giây. Xem status.json, clock.json, report.md và log cả hai máy trước khi cân nhắc ma trận. Pilot không tự chuyển sang matrix.

Khi được phép chạy riêng ma trận đầy đủ, dùng lệnh sau.

~~~powershell
python -B benchmark/multi_client.py matrix
~~~

Mỗi mức 10, 50, 100, 200 VUs chia đôi, 3 vòng, dịch thứ tự Nginx 8080, HAProxy 8081 và Envoy 8082 sau mỗi vòng và mức tải. 36 lượt chính 30 giây, mỗi lượt có warm-up riêng 5 giây. Nghỉ 10 giây giữa các cặp cộng thời gian SSH/SCP. Mọi GET đều dùng http://<LB_WINDOWS_IP>:<port>/api. Wrapper gọi hàm GET và check status 200 của envoy-diagnostic.js, tương đương rest-api.js, có log chi tiết khi lỗi. Không phân tích JSON mỗi request thành công. Check payload trước phiên không chứng minh toàn vẹn tất cả phản hồi trong tải.

## Đồng bộ và dừng

Mỗi worker trả lời 7 ping, chọn RTT nhỏ nhất. Offset Ubuntu = giờ Ubuntu trừ trung điểm gửi và nhận Windows. Huỷ nếu RTT tốt nhất >100 ms hoặc |offset| >1 giây. Cả hai chờ đích UTC cách 2 giây, Ubuntu cộng offset. process.json ghi thời gian gọi và kết thúc tiến trình theo đồng hồ cục bộ. metrics.json dùng k6 scenario.startTime quy về Windows và độ dài thực từ http_reqs.count / http_reqs.rate, bao gồm thời gian hoàn tất request đang chạy. Đây là ước lượng cửa sổ scenario, không phải truy vết từng request. Độ bất đối xứng mạng và trôi đồng hồ có thể gây sai số. Cảnh báo nếu lệch >100 ms, giao/hợp thời gian <95% hoặc giao <95% thời lượng đặt.

Ctrl+C đóng stdin hai worker. Controller kiểm tra tiến trình mỗi 250 ms. Worker dừng k6 khi EOF hoặc mất nhịp 5 giây, chờ tối đa 3 giây rồi kill. Khi một worker thoát lỗi, phiên dừng và cố lấy dữ liệu còn lại. Lỗi HTTP được giữ, không tự chạy bù. Mất mạng có thể khiến SCP thiếu tệp. Kiểm tra bản gốc Ubuntu trong ~/load-balancer-benchmark/multi-client/<RUN-ID>/ trước mọi thao tác phục hồi.

## Minh chứng và chỉ số

Windows ghi benchmark/results/multi-client/<RUN-ID>/. metadata.json ghi cấu hình, phiên bản và Git. Mỗi thư mục lượt có windows/ và ubuntu/ chứa k6.json gốc, process.json, execution.log, errors.jsonl, metrics.json khi hoàn tất. Ubuntu có ubuntu.jsonl, Windows và năm container nằm trong docker.jsonl cấp lượt. Mẫu tài nguyên tổng hợp chỉ lấy trong khoảng chồng lấp. Dữ liệu Ubuntu theo đồng hồ Ubuntu. CPU %, RAM và swap MiB. CPU Docker có thể vượt 100%. Cảnh báo CPU client từ 95%, RAM khả dụng Windows dưới 2 GiB hoặc Ubuntu dưới 256 MiB, swap Ubuntu đang dùng, load 1 phút từ 4, thiếu mẫu hoặc khoảng trống. Mẫu ngắn có thể bỏ sót đỉnh. Xem notes và trạng thái từng warm-up.

- N = N Windows + N Ubuntu. RPS = N / (kết thúc muộn nhất − bắt đầu sớm nhất). Thời gian giao = max(0, kết thúc sớm nhất − bắt đầu muộn nhất). Không chia toàn bộ N cho riêng thời gian giao.
- Average ms = tổng (avg từng client × count của http_req_duration tương ứng) / tổng count. Không có P95 gộp. Phân vị mỗi client lưu riêng.
- Error rate = tổng số http_req_failed có giá trị true / N. Trong JSON --summary-export bộ đếm true là passes. Check HTTP 200 và non-200 lưu riêng vì tiêu chí HTTP của k6 có thể khác check. Đối chiếu số request, iteration, check, latency sample và event lỗi. Kiểm tra cảnh báo trước khi sử dụng.
- runs và groups có JSON, CSV và report.md. SD mẫu n−1, trống nếu n<2. Kết quả khả dụng của lượt lỗi vẫn được giữ. warm-* không tham gia bảng chính. INCOMPLETE là phiên bị gián đoạn, REVIEW cần xem chi tiết. Chỉ so sánh cùng tổng VUs và lưu ý khác biệt cách tính RPS và overhead ghi log với REST Matrix.

## Thăm dò riêng và biên lấy mẫu

Lệnh python -B benchmark/multi_client.py exploratory tạo RUN-ID riêng, mode exploratory, một warm-up Nginx 5 giây và một lượt 30 giây 50/50 VUs. Không chạy tiếp mức tải khác. Nếu warm-up FAILED hoặc thiếu toàn bộ mẫu của một client, dừng trước lượt đo. Worker kiểm tra RAM trước tải và khoảng mỗi giây, dừng khi Windows còn dưới 1024 MiB hoặc Ubuntu dưới 128 MiB. Đây là ngưỡng bảo vệ vận hành do công cụ chọn. Lỗi tiến trình hoặc lỗi giám sát Docker phát hiện được sẽ ngắt cặp worker.

Cửa sổ giao dùng kết thúc ước tính bằng thời điểm scenario bắt đầu cộng count/rate. Chỉ nhận mẫu có đủ hai mốc với lo <= start < t <= hi. Ubuntu ghi mốc trước khi đọc bộ đếm CPU đầu và sau khi lấy mẫu cuối, quy đổi theo offset khi lọc. Windows dùng khoảng bao hai lần đọc GetSystemTimes. Docker dùng khoảng bao lệnh stats --no-stream, không quan sát được thời gian nội bộ Docker Engine lấy hai bộ đếm. RAM là giá trị tức thời, không phải trung bình liên tục trong mỗi khoảng. Số mẫu và các cực trị chỉ đại diện cho mẫu được giữ. Lượt FAILED vẫn nằm trong runs và báo cáo, groups dùng mọi giá trị hiện có và n riêng cho từng chỉ số, không điền 0 thay cho dữ liệu thiếu.

## Phiên bản multi-2.0-paused

Chế độ sync-test chạy 1 VU mỗi bên, warm-up 5 giây rồi đo 6 giây. explore200 là phiên exploratory riêng với Nginx 100+100 VUs, warm-up 5 giây và một lượt 30 giây. Chỉ dùng sau khi kiểm chứng sync-test và preflight. Mỗi worker chạy k6 --paused với API loopback cổng tạm, xác nhận trạng thái chờ và vus-max trước đích UTC ít nhất 1 giây. Worker ngủ bằng Event.wait rồi PATCH /v1/status để tiếp tục. barrier.json lưu mốc theo đồng hồ cục bộ. Không sleep trong workload. Giữ constant-vus và dùng scenario.startTime cộng count/rate để ước tính kết thúc, có thể gồm thời gian hoàn tất request. FIRST_MS ghi VU 1 bắt đầu iteration đầu, là chỉ báo gần lúc gọi GET, không phải timestamp gói tin đầu tiên. Cảnh báo khi lệch scenario hoặc FIRST_MS >100 ms hoặc chồng lấp dưới 95%.

k6-process.jsonl ghi CPU tiến trình theo delta thời gian CPU user + kernel chia thời gian thực, 100% tương đương một CPU logic. Windows dùng GetProcessTimes và working set, Ubuntu dùng /proc/PID/stat và RSS, RAM MiB. CPU host là % toàn hệ thống. Kiểm tra CPU host khoảng một giây/lần, dừng nếu >=98% trong 5 khoảng liên tiếp. Không dừng do một đỉnh CPU. Kiểm tra RAM nghiêm trọng và heartbeat vẫn áp dụng. Chặn lượt chính sync-test/explore200 khi warm-up lỗi, thiếu mẫu, đồng bộ ngoài ngưỡng, RAM khả dụng dưới 2048/256 MiB hoặc CPU trung bình host từ 98%.

## Ma trận theo giai đoạn

Dùng `python -B benchmark/multi_client.py plan` để xem toàn bộ lịch. Thêm `--stage A`, `--stage B` hoặc `--stage C` vào plan, check hoặc matrix để chọn đúng một giai đoạn. A gồm 10 và 50 VUs (18 lượt), B gồm 100 VUs (9 lượt), C gồm 200 VUs (9 lượt). Giữ thứ tự xoay của lịch chung. Mỗi lần gọi có RUN-ID riêng, số thứ tự bắt đầu từ 001. Matrix không kèm --stage vẫn chạy cả 36 lượt.

~~~powershell
python -B benchmark/multi_client.py check --stage A
python -B benchmark/multi_client.py matrix --stage A
~~~

Matrix áp dụng kiểm tra warm-up của explore200 trước mỗi lượt đo. P95, P99 và P99.9 trong groups là trung bình và SD mẫu qua các lần lặp của từng client riêng. Hậu tố p99_9_ms tương ứng p(99.9) của http_req_duration trong k6.json.
