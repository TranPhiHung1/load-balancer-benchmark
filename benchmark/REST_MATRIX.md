# Đo REST từ Ubuntu Client 01

Từ PowerShell tại gốc dự án dùng Python 3.10+, OpenSSH (ssh, scp), Git, Docker Desktop và Windows PowerShell. Ubuntu cần python3, curl, k6 và thư mục ~/load-balancer-benchmark. Đặt LB_WINDOWS_IP và LB_SSH_HOST theo [README](../README.md) trước khi kết nối. Windows và VM VMware bridged dùng chung laptop i7-13650HX 24 GB. Cấu hình dự kiến của VM là 4 vCPU, 2 GB. Đối chiếu nproc, free và phiên bản trong metadata trước khi so sánh.

## SSH lần đầu

Đối chiếu fingerprint máy Ubuntu qua console VM với khóa máy chủ SSH trước khi tin cậy. Dùng khóa hiện có nếu đã cấu hình. Nếu chưa có, tạo khóa cá nhân với passphrase, từ chối ghi đè nếu được hỏi. Bật dịch vụ OpenSSH Authentication Agent trên Windows nếu cần, rồi nạp khóa trong tài khoản chạy benchmark. Chỉ chuyển file .pub. Lệnh cài khóa dưới đây dùng mật khẩu Ubuntu do ssh hỏi trực tiếp một lần.

~~~powershell
ssh-keygen -t ed25519 -f "$HOME\.ssh\id_ed25519"
ssh-add "$HOME\.ssh\id_ed25519"
Get-Content "$HOME\.ssh\id_ed25519.pub" | ssh $env:LB_SSH_HOST 'umask 077; mkdir -p ~/.ssh && tr -d "\r" >> ~/.ssh/authorized_keys'
ssh -o BatchMode=yes $env:LB_SSH_HOST 'k6 version'
~~~

## Quy trình

~~~powershell
python benchmark/rest_matrix.py plan
python -B benchmark/test_rest_matrix.py -v
python benchmark/rest_matrix.py preflight
~~~

Plan chỉ in lịch. Test đọc bản lưu Nginx 100 VUs, dùng dữ liệu kiểm thử trong thư mục tạm và lấy docker stats thật. Preflight lưu metadata, kiểm tra container, SSH, thông tin Ubuntu và một GET /api yêu cầu HTTP 200 từ Ubuntu cho mỗi LB đã chọn. Kiểm tra thông số VM thực tế bằng metadata, công cụ không bắt buộc phiên bản hay cấu hình cụ thể.

Hai lệnh sau sinh tải. Chạy thử và kiểm tra log, số mẫu, thời lượng cùng trạng thái trước khi chạy chính thức.

~~~powershell
python benchmark/rest_matrix.py run --lbs nginx --loads 10 --seconds 10 --repeats 1 --warmup 5 --rest 10
python benchmark/rest_matrix.py run
~~~

Mặc định 10/50/100/200 VUs, ba vòng mỗi mức, dịch thứ tự Nginx, HAProxy, Envoy một vị trí mỗi vòng và mỗi mức. Nghỉ 10 giây sau lượt chính trước cặp kế tiếp. Mỗi cặp chạy tuần tự warm-up 5 giây cùng số VU và đo 30 giây bằng hai tiến trình k6 riêng. Có độ trễ SCP và SSH giữa hai tiến trình. Mỗi iteration dùng một GET và một check status is 200 theo bản chụp benchmark/rest-api.js từ Windows. Không thay đổi scripts/rest-api.js trên VM. Redirect có thể khiến số request lệch.

## Minh chứng

Mỗi phiên preflight hoặc run có benchmark/results/rest-matrix/<UTC-UUID>/metadata.json cùng bản sao cấu hình trong repo. Trên VM, phiên run dùng ~/load-balancer-benchmark/runs/<UTC-UUID>/. SCP kéo từng thư mục con, bản gốc vẫn trên VM nếu mất kết nối. Không chạy lại vào ID cũ. Khi cần phục hồi, sao chép bằng scp -r vào thư mục mới riêng. Không đưa nội dung nhạy cảm của log hoặc metadata lên Git.

- Mỗi lượt có status.json, ssh.log, docker.jsonl (gồm Windows), ubuntu.jsonl, execution.log, window.json và k6.json nếu thu được. warm-* lưu riêng. Ctrl+C đóng stdin SSH để worker dừng k6 và chờ docker stats đang lấy mẫu kết thúc. Có thể mất vài giây. Mất mạng có thể làm thiếu tệp. Worker có giới hạn thời gian bằng thời lượng yêu cầu cộng 50 giây.
- runs.json/csv và groups.json/csv cùng report.md chỉ tổng hợp lượt chính đã thử. FAILED khi lỗi thực thi, thiếu JSON hợp lệ, lệch counts hoặc lỗi HTTP. WARN khi thiếu mẫu hoặc CPU client chạm 95%. Xem notes kể cả khi FAILED. Phiên dừng khi warm-up lỗi hoặc không xác nhận được k6 kết thúc bình thường. REVIEW yêu cầu xem từng lượt. Không xếp hạng tự động.
- Thời gian Unix giây. Ubuntu đọc /proc mỗi giây, RAM dùng bằng tổng trừ available, CPU loại idle và iowait. Windows dùng GetSystemTimes và GlobalMemoryStatusEx. Docker stats --no-stream lấy liên tục từng đợt, CPU container có thể vượt 100%. CPU tính %, RAM và swap MiB, load average 1/5/15 phút. Trung bình số học và max theo mẫu. Cảnh báo khoảng trống trên 2,5 giây Ubuntu hoặc 6 giây Docker/Windows.
- Cửa sổ Ubuntu tính từ lúc gọi k6, Windows từ lúc nhận START qua SSH. Cắt ở thời lượng yêu cầu hoặc khi tiến trình kết thúc nếu sớm hơn. Chỉ nhận đợt Docker nằm trọn cửa sổ. Đây là xấp xỉ theo tiến trình, có sai số khởi động, truyền SSH và chu kỳ lấy mẫu Docker. JSON k6 có thể gồm request hoàn tất trong graceful stop. Không ghép đồng hồ hai máy. Mẫu ngắn có thể thiếu đỉnh tải.
- Độ trễ ms, error_rate từ 0 đến 1, http200 là số check đạt. Mean P95 là trung bình P95 từng lượt, không phải P95 gộp request. SD mẫu chia n−1, để trống nếu n < 2. n đếm các lượt có chỉ số kể cả lượt lỗi. Đối chiếu n với kế hoạch và xem dữ liệu thiếu trước khi diễn giải. CPU client, backend hoặc tranh chấp CPU/RAM trên cùng laptop đều có thể giới hạn RPS. Chưa thể suy ra giới hạn LB chỉ từ RPS.
