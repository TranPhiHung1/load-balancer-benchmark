# Tổng hợp kỹ thuật báo cáo đồ án

**Đề tài** — Triển khai và đánh giá các hệ thống Load Balancer (Nginx, HAProxy, Envoy)
**Chốt nội dung ngày 23/12/2026**

**Đọc trước khi đưa vào Word.** Mục 1–11 giữ hồ sơ nền được rà soát ngày 11/12, gồm bộ 15 lượt tháng 11. Những ghi chú chưa xác minh và số dòng mã nguồn ở phần này thuộc thời điểm đó. Mục 12–18 cập nhật cấu hình, số liệu tháng 12 và kết luận cuối. Hướng dẫn triển khai hiện hành nằm trong [README](README.md).

**Kết quả lịch sử** — RUN chính thức ngày 15/11/2026 có đủ 15/15 lượt PASS và 15 phép đo CPU/RAM của proxy. Mỗi tổ hợp chạy một lần ở 10 VUs trong 30 giây.

## 1. Tổng quan dự án

Đồ án xây dựng lab so sánh ba reverse proxy Layer 7 trên cùng hai backend, quan sát phân phối tải theo bốn thuật toán, kiểm thử REST/HTTP/2/gRPC Unary, mô phỏng lỗi backend có kiểm soát qua Dashboard và phân tích các RUN đã lưu. Mã hiện tại triển khai đầy đủ các tuyến demo và tuyến benchmark, giao diện lý thuyết, giám sát tài nguyên và quản lý RUN. Mức xác nhận từng kịch bản được trình bày ở mục 5.

- Repository [TranPhiHung1/load-balancer-benchmark](https://github.com/TranPhiHung1/load-balancer-benchmark), remote `origin`, nhánh `master` theo dõi `origin/master`. HEAD cục bộ `111e8ac0483f125406d0c8e4c68d68100e5ddfd5`, “docs: finalize load balancer benchmark project and dashboard”. Working tree sạch trước khi tạo bản tổng hợp. Thông tin nhánh từ Git cục bộ.
- `docker-compose.yml` định nghĩa năm service và ánh xạ cổng. `backend/backend-{1,2}/` chứa Express, Dockerfile và lockfile riêng. `backend/shared/` và `backend/proto/` chứa dịch vụ gRPC và hợp đồng protobuf.
- `nginx/`, `haproxy/`, `envoy/` chứa cấu hình proxy. `tools/` chứa generator TLS, verifier, script kiểm thử, helper Envoy và tổng hợp kết quả. `benchmark/` chứa bốn script k6 cho năm workload, runner PowerShell lịch sử và evidence trong `benchmark/results/`.
- `dashboard/` chứa HTTP server Node, reader, runner, Docker monitor, quản lý failover, lưu trữ và test. `dashboard/public/` chứa giao diện. `dashboard/results/` giữ RUN runtime ngoài Git. `docs/` chứa tài liệu kỹ thuật, lệnh demo, lịch sử xác minh và kết quả Chương 4 cũ.
- `certs/` là chứng chỉ sinh tại máy. Các thư mục `dashboard/test-job-*`, fixture/thùng rác kiểm thử và baseline hash phục vụ hồi quy. Báo cáo Word/PDF, đề cương, slide và tư liệu ảnh cục bộ nằm ngoài phần mã theo dõi bởi Git.

| Thành phần | Bằng chứng phiên bản |
|---|---|
| CLI đo ở lần rà soát | Git 2.51.0.windows.1, Node.js 24.11.0, npm 11.6.1, Docker CLI 29.7.2, Compose v5.3.1, k6 2.2.0 Windows amd64. Docker Engine chưa truy cập được trong phiên rà soát. |
| RUN chính thức | k6 2.2.0, commit k6 `00a9a1b7f5`, Go 1.26.5, Windows amd64. Docker Engine Linux, API 1.55. Năm container được ghi nhận running trong preflight. |
| Image proxy | `nginx:latest`, `haproxy:latest`, `envoyproxy/envoy:v1.39-latest`. Metadata có image ID cho cả năm container. Tag có thể thay đổi và metadata thiếu đầu ra version binary. |
| Backend | Base image `node:22-alpine` theo hai Dockerfile. Hai lockfile cùng khóa Express 5.2.1, `@grpc/grpc-js` 1.14.7, `@grpc/proto-loader` 0.8.1. Patch Node runtime của RUN chưa xác minh. |
| Dashboard và tools | Dashboard 1.0.0 yêu cầu Node ≥20 và chỉ dùng module tích hợp. Tools lockfile có hai thư viện gRPC cùng phiên bản với backend, node-forge 1.4.3 và yaml 2.9.1. |
| Công cụ đề xuất | Prometheus, Grafana, nhiều máy phát tải, HA giữa proxy và giám sát mạng là hướng phát triển. WSL2 là backend triển khai Windows được hướng dẫn, phiên bản WSL/Docker Desktop tại thời điểm RUN chưa xác minh. |

## 2. Kiến trúc hệ thống

```mermaid
flowchart LR
  subgraph W["Windows host"]
    C["Browser / curl / verifier Node"]
    K["k6"]
    D["Dashboard Node 127.0.0.1:5173"]
    E["Docker Desktop Linux Engine / Compose"]
  end
  subgraph N["Compose default bridge — {project}_default"]
    NG["nginx-lb<br/>8080 → 80 · 8440 → 443 · 9440 → 9443"]
    HA["haproxy-lb<br/>8081 → 80 · 8441 → 443 · 9441 → 9443"]
    EN["envoy-lb<br/>8082 → 80 · 8442 → 443 · 9442 → 9443"]
    B1["backend-1<br/>3001 → 3001 REST · 50051 gRPC nội bộ"]
    B2["backend-2<br/>3002 → 3002 REST · 50051 gRPC nội bộ"]
    NG <-->|HTTP REST / gRPC h2c| B1 & B2
    HA <-->|HTTP REST / gRPC h2c| B1 & B2
    EN <-->|HTTP REST / gRPC h2c| B1 & B2
  end
  C <-->|UI và JSON| D
  C <-->|REST, HTTPS h2, gRPC TLS| NG & HA & EN
  K <-->|Request hoặc RPC và phản hồi| NG & HA & EN
  D <-->|Probe REST qua cổng host| NG & HA & EN & B1 & B2
  C <-->|REST trực tiếp| B1 & B2
  E -.->|Tạo và quản lý container| N
```

| Luồng | Host vào proxy | Proxy đến backend | Kết quả |
|---|---|---|---|
| REST và Keep-Alive | `http://localhost:8080/8081/8082`, mỗi proxy một cổng, `GET /api` | HTTP cleartext ở 3001 hoặc 3002 | JSON `message` và `port` |
| REST HTTP/2 | `https://localhost:8440/8441/8442`, `GET /api`, ALPN h2 | HTTP tới Express trên 3001 hoặc 3002 | Cùng schema JSON REST |
| gRPC Unary | `localhost:9440/9441/9442`, TLS/HTTP/2 | HTTP/2 cleartext h2c đến cổng 50051 | Protobuf `message`, `backend` và gRPC status |
| Demo thuật toán | HTTP cổng 808x, `/api`, `/api/wrr`, `/api/least`, `/api/iphash` | Ba đường dẫn chuyên biệt được viết lại thành `/api` | JSON xác định backend, thêm header IP nguồn trên tuyến IP Hash |
| REST trực tiếp | `http://localhost:3001/api` và `http://localhost:3002/api` | Qua port mapping vào container backend | Mỗi cổng cố định một backend |

Compose không khai báo network đặt tên riêng. `docker compose config --networks` trả khóa `default`, tên bridge thực tế phụ thuộc project. Trong lab, client chọn một proxy bằng cổng đích. Cả ba chạy độc lập và dùng chung backend. Demo failover xử lý lỗi **backend** sau một proxy. Nếu proxy được gọi hoặc host gặp sự cố, lab thiếu VIP, DNS failover hay tầng cân bằng bên ngoài để chuyển đích tự động.

```mermaid
flowchart TD
  UI["Browser: Demo / Failover / Benchmark"] <-->|HTTP loopback| API["Dashboard server.cjs"]
  API -->|Probe HTTP / NDJSON| PROXY["Proxy và backend"]
  API -->|Docker inspect / stop / start| ENG["Docker Engine cục bộ"]
  API --> WEB["Web runner: một workload, các proxy được chọn"]
  PS["run-full-benchmark.ps1"] --> FULL["Full runner: 15 bài tuần tự"]
  WEB & FULL --> LOCK["Khóa benchmark và kiểm tra lease failover"]
  LOCK --> K6["Tiến trình k6"]
  LOCK --> RM["resource-monitor.cjs"]
  RM <-->|Stats của proxy theo workload| ENG
  K6 --> OUT["dashboard/results/RUN: JSON, log, metadata, runs, CPU/RAM"]
  RM --> OUT
  HIST["benchmark/results: RUN lịch sử"] --> RD["results.cjs + benchmark-policy"]
  OUT --> RD
  RD --> API
```

## 3. Cài đặt và triển khai từ đầu trên Windows PowerShell

### 3.1 Chuẩn bị máy

Dùng Windows được Docker Desktop hỗ trợ, bật ảo hóa phần cứng và dành dung lượng cho image, build cache và bản sao RUN. Tài liệu Docker Desktop nêu tối thiểu 8 GB RAM cho Windows. Đây là yêu cầu cài Docker Desktop. Repository thiếu cấu hình CPU/RAM/đĩa tối thiểu đã đo riêng cho lab và thông số phần cứng của máy tạo RUN. [Docker Desktop trên Windows](https://docs.docker.com/desktop/setup/install/windows-install/)

1. Cài Git for Windows và mở lại PowerShell để Git có trong PATH. [Git for Windows](https://git-scm.com/install/windows)
2. Trong PowerShell quản trị, nếu chưa có WSL, chạy `wsl --install`, khởi động lại nếu được yêu cầu, rồi chạy `wsl --update` và `wsl --status`. Cài Docker Desktop với WSL2 backend, chọn Linux containers, mở ứng dụng và chờ Engine sẵn sàng. [Cài WSL](https://learn.microsoft.com/windows/wsl/install) · [Docker với WSL2](https://docs.docker.com/desktop/features/wsl/)
3. Cài Node.js ≥20 có kèm npm để chạy Dashboard, generator TLS và verifier. Node.js backend được Dockerfile cung cấp. [Node.js](https://nodejs.org/en/download)
4. Cài k6 nếu định phát tải hoặc dùng preflight của runner. Xem RUN đã lưu, chạy REST smoke và verifier Node không cần k6. [Cài k6](https://grafana.com/docs/k6/latest/set-up/install-k6/)

```powershell
git --version
node -v
npm.cmd -v
docker --version
docker compose version
docker version                 # Cần có cả Client và Server
k6 version                     # Chỉ cần khi dùng runner k6
```

### 3.2 Clone, cài dependencies và chạy hệ thống

```powershell
Set-Location -LiteralPath 'D:\'
git clone --branch master https://github.com/TranPhiHung1/load-balancer-benchmark.git
Set-Location -LiteralPath 'D:\load-balancer-benchmark'
git rev-parse HEAD

npm.cmd ci --prefix .\tools
node .\tools\generate-certs.cjs
docker compose config --quiet
docker compose up -d --build
docker compose ps -a
docker compose logs --tail 50
```

Nếu đã clone thì vào thư mục gốc của repository trước các lệnh từ `npm.cmd ci`. Dùng nhánh chứa bộ bàn giao tháng 12 để có trang Kết quả. Compose mặc định không yêu cầu file `.env`. Generator sinh bộ chứng chỉ tự ký localhost cho lab ở `certs/`; kiểm tra hiện trạng trước khi tạo lại. Backend cài npm trong image qua `npm ci --omit=dev`. Dashboard không cần `npm install`. Tránh chạy backend host ở cùng cổng với Compose khi đang dùng lab.

### 3.3 Smoke test và mở Dashboard

Từ thư mục gốc vừa clone, kiểm tra REST trực tiếp và qua từng proxy, sau đó kiểm tra binary và giao thức.

```powershell
foreach ($port in 3001,3002,8080,8081,8082) {
    curl.exe --fail --show-error --silent --max-time 5 "http://localhost:$port/api"
    if ($LASTEXITCODE -ne 0) { throw "REST check failed at port $port" }
}
docker compose exec -T nginx nginx -V
docker compose exec -T nginx nginx -t
docker compose exec -T haproxy haproxy -vv
docker compose exec -T haproxy haproxy -c -f /usr/local/etc/haproxy/haproxy.cfg
docker compose exec -T envoy envoy --version
docker compose exec -T envoy envoy --mode validate -c /etc/envoy/envoy.yaml
node .\tools\verify.cjs
```

Verifier `tools/verify.cjs:9–62` dùng CA là chứng chỉ lab và kiểm tra ALPN h2, HTTP 200, JSON cũng như 40 RPC/proxy qua một channel TLS, payload và sự xuất hiện của cả hai backend. `tools/validate.ps1` gộp generator, Compose up, binary checks và verifier có chờ readiness. Backend h2c trực tiếp chỉ truy cập được trong mạng Compose theo thiết lập chuẩn. Smoke trực tiếp có phương án riêng trong `tools/test-local.cjs`.

```powershell
# PowerShell thứ nhất, tại thư mục gốc
node .\dashboard\server.cjs

# PowerShell thứ hai
Start-Process 'http://127.0.0.1:5173/'
Invoke-RestMethod 'http://127.0.0.1:5173/api/status'
Invoke-RestMethod 'http://127.0.0.1:5173/api/benchmark/config'
```

Dừng Dashboard bằng Ctrl+C sau khi job đã kết thúc và backend đã được phục hồi. Từ thư mục gốc dùng `docker compose stop` để giữ container hoặc `docker compose down` để gỡ container/network dự án. `docker compose start` dùng với bộ container đã tạo rồi dừng. Tài liệu lệnh chi tiết ở [docs/DEMO-COMMANDS.md](docs/DEMO-COMMANDS.md).

### 3.4 Sao lưu và phục hồi RUN chính thức

Clone chỉ mang theo dữ liệu benchmark lịch sử do Git theo dõi. Chép nguyên thư mục RUN chính thức từ máy nguồn qua thiết bị hoặc ổ chia sẻ được phép. RUN có 15 JSON, 15 log, 15 ZIP đi kèm, `runs.json`, `metadata.json`, `k6-version.txt` và `resource-metrics.json`. Reader tìm JSON theo tên file và ghép metadata theo cặp proxy/workload. Giữ nguyên chuỗi đường dẫn tuyệt đối lịch sử bên trong metadata để bảo toàn chứng cứ. Dashboard cần thư mục đã giải nén đúng tên dưới `dashboard/results/`.

```powershell
# Máy nguồn, ổ E: là ví dụ thiết bị lưu trữ chuyển dữ liệu
# Chạy từ thư mục gốc của repository
$runId = 'web-full-2026-11-15T14-13-23-595Z-106fae93'
$sourceRun = Join-Path '.\dashboard\results' $runId
$transferRun = Join-Path 'E:\LB-evidence' $runId
if (Test-Path -LiteralPath $transferRun) { throw 'Transfer destination already exists' }
New-Item -ItemType Directory -Path 'E:\LB-evidence' -Force | Out-Null
Copy-Item -LiteralPath $sourceRun -Destination $transferRun -Recurse

# Máy đích, giữ nguyên $runId và $transferRun như khai báo trên
Set-Location -LiteralPath 'D:\load-balancer-benchmark'
$targetRoot = '.\dashboard\results'
$targetRun = Join-Path $targetRoot $runId
if (Test-Path -LiteralPath $targetRun) { throw 'Target RUN already exists' }
New-Item -ItemType Directory -Path $targetRoot -Force | Out-Null
Copy-Item -LiteralPath $transferRun -Destination $targetRun -Recurse
function Get-RunManifest($directory) {
    Get-ChildItem -LiteralPath $directory -File | Sort-Object Name | ForEach-Object {
        '{0} {1}' -f $_.Name, (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash
    }
}
$diff = Compare-Object (Get-RunManifest $transferRun) (Get-RunManifest $targetRun)
if ($diff) { $diff; throw 'Run file checksums differ' }
```

Có thể chạy cùng hàm trên máy nguồn để đối chiếu bản gốc và ổ chuyển. Mở Benchmark, chọn RUN ghim với đủ năm workload và kiểm tra tài nguyên. Quá trình sao lưu chỉ cần truy cập file. Runner tạo RUN mới nếu thực thi k6. Các đường dẫn PowerShell phía trên dùng ổ D: cho bản clone và E: cho bản chuyển, thay bằng ổ thực tế trên máy mới.

### 3.5 Lỗi thường gặp và mức xác minh

| Hiện tượng | Kiểm tra hoặc xử lý |
|---|---|
| Docker CLI có nhưng named pipe không tồn tại | Mở Docker Desktop, chờ Linux Engine, kiểm tra `docker version`, `docker context ls`, `docker compose ps -a`. |
| Cổng bị chiếm | `Get-NetTCPConnection -State Listen -LocalPort 5173,3001,3002,8080,8081,8082,8440,8441,8442,9440,9441,9442`. Dashboard có thể chuyển cổng bằng `$env:DASHBOARD_PORT = '5174'` trước khi chạy Node. Giữ đồng bộ mapping và runner khi đổi cổng proxy. |
| npm bị chặn khi gọi `npm.ps1` | Dùng `npm.cmd`. Nếu k6/Node thiếu PATH, mở PowerShell mới sau cài đặt và kiểm tra `Get-Command k6,node,npm.cmd`. |
| TLS hoặc HTTP/2 lỗi | Kiểm tra chứng chỉ đủ file và mount đúng, xem log proxy, xác nhận ALPN bằng verifier. Nếu Nginx không nhận `http2 on` hoặc `resolve`, xác minh binary/module và phiên bản image. |
| gRPC UNAVAILABLE | Kiểm tra log backend, upstream cổng 50051 và HTTP/2/h2c, TLS cổng 944x. Kiểm tra sẵn sàng của backend sau khi container vừa start. |
| Dashboard báo N/A/Offline | Phân biệt tình trạng Docker Engine, HTTP probe, JSON summary/metadata thiếu và resource API lỗi. Kiểm tra quyền named pipe cục bộ và đường dẫn RUN chính thức. |

**Đã xác minh trong lần rà soát** — phiên bản CLI, Git, `docker compose config --quiet`, network mặc định và đọc dữ liệu RUN. `docker compose ps -a` thất bại vì thiếu named pipe Linux Engine. **Chưa thực thi lại** — cài phần mềm trên máy mới, clone từ xa, build/start/stop, verifier, thao tác failover, sao chép qua ổ E: và chạy k6. Kết quả cũ được đánh dấu riêng theo evidence.

## 4. Phân tích mã nguồn và cấu hình

### 4.1 Backend và Compose

Hai `backend/backend-{1,2}/server.js:1–19` khởi chạy gRPC rồi Express. REST bind `0.0.0.0` và lấy `REST_PORT` nếu được cung cấp. Trường JSON `port` là mã backend cố định 3001/3002 nên có thể khác cổng listen nếu đổi biến môi trường. Trong cụm gốc, backend chỉ khai báo `GET /api`, payload nhẹ và không có cơ sở dữ liệu. [Backend 1](backend/backend-1/server.js#L8) · [Backend 2](backend/backend-2/server.js#L8)

```protobuf
service GreeterService {
  rpc SayHello (HelloRequest) returns (HelloReply);
}
message HelloRequest { string name = 1; }
message HelloReply {
  string message = 1;
  string backend = 2;
}
```

Proto dùng `proto3`, package `benchmark`. Handler tải động proto và trả `Hello <name>` cùng ID backend. `GRPC_PORT` mặc định 50051, dùng `ServerCredentials.createInsecure()` trong mạng Docker. Hai Dockerfile dùng build context `./backend`, copy manifest và chạy npm theo lockfile, sau đó đưa mã riêng, `shared` và `proto` vào image. `EXPOSE` là khai báo cổng image. Compose chỉ publish REST của backend. [Proto](backend/proto/greeter.proto#L1) · [gRPC server](backend/shared/grpc-server.js#L3) · [Dockerfile](backend/backend-1/Dockerfile#L1) · [Compose](docker-compose.yml#L1)

Compose mount cấu hình và cert chỉ đọc. `depends_on` sắp thứ tự start. File Compose thiếu `healthcheck`, vì vậy `running` không đủ để kết luận ứng dụng sẵn sàng. Proxy có cơ chế kiểm tra upstream riêng.

### 4.2 Thuật toán và tuyến

| Thuật toán | Nginx | HAProxy | Envoy |
|---|---|---|---|
| RR `/api` | upstream mặc định vòng tròn | `balance roundrobin` | `ROUND_ROBIN` |
| WRR `/api/wrr` | `weight=3` và `weight=1` | RR với `weight 3`, `weight 1` | RR và endpoint weight 3/1 |
| Least `/api/least` | `least_conn` | `balance leastconn` | `LeastRequest` với `selection_method: FULL_SCAN` |
| Affinity `/api/iphash` | `ip_hash`, DNS Docker có `resolve` | `balance source`, `hash-type consistent sdbm avalanche` | `RING_HASH` trên header IP nguồn do proxy gán |

Với hai backend khỏe, WRR có tỷ lệ kỳ vọng 75/25 theo số lượt phân phối, không phải tỷ lệ CPU hay bảo đảm với mọi cửa sổ đo. Least Connections theo dõi kết nối đang hoạt động. Envoy xét request đang xử lý và cấu hình lab quét toàn bộ endpoint với trọng số bằng nhau. Nginx IP Hash dùng ba octet đầu của IPv4 hoặc toàn bộ IPv6. NAT có thể gom nhiều client vào cùng khóa. Affinity có thể đổi khi topology hoặc sức khỏe backend thay đổi. [NGINX upstream](https://nginx.org/en/docs/http/ngx_http_upstream_module.html) · [HAProxy backend](https://www.haproxy.com/documentation/haproxy-configuration-tutorials/proxying-essentials/configuration-basics/backends/) · [Envoy load balancing](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/load_balancing/load_balancers)

Nginx dùng nhóm upstream riêng; trích tuyến Least trong `nginx/nginx.conf:47–51,73–78`.

```nginx
upstream least_backends {
    zone least_backends 64k;
    least_conn;
    server backend-1:3001 weight=1 max_fails=3 fail_timeout=5s;
    server backend-2:3002 weight=1 max_fails=3 fail_timeout=5s;
}
```

Nginx REST dựa trên lỗi quan sát từ request (`max_fails=3 fail_timeout=5s`), không có active probe trong file này. Ba tuyến demo đặt timeout kết nối 750 ms. Sau cửa sổ loại tạm có thể thử lại backend. Các directive khác theo mặc định của module tương ứng nếu không ghi rõ. Tuyến gRPC có upstream riêng và không khai báo cùng bộ ngưỡng REST. [Nginx](nginx/nginx.conf#L36)

HAProxy định tuyến theo ACL đường dẫn, sau đó đổi path về `/api` ở backend chuyên biệt. Trích các dòng của backend affinity ở `haproxy/haproxy.cfg:42–51`.

```haproxy
balance source
hash-type consistent sdbm avalanche
timeout connect 750ms
retries 1
option redispatch 1
http-request set-path /api
```

HAProxy REST dùng TCP check `inter 2s fall 3 rise 2`. Defaults: connect 5 s, client/server 30 s; WRR và Least đặt connect 1 s. Tuyến gRPC dùng `check proto h2` và không cấu hình RPC health service. Redispatch ghi rõ ở tuyến source hash, có thể chuyển sang backend còn khả dụng khi kết nối thất bại. [HAProxy](haproxy/haproxy.cfg#L5)

Envoy dùng `STRICT_DNS` và active TCP health check. Ví dụ cụm ứng dụng mặc định, `envoy/envoy.yaml:166–175`.

```yaml
connect_timeout: 5s
type: STRICT_DNS
lb_policy: ROUND_ROBIN
health_checks:
  - timeout: 2s
    interval: 2s
    unhealthy_threshold: 3
    healthy_threshold: 2
    tcp_health_check: {}
```

Ba cụm demo dùng connect timeout 750 ms, tắt healthy panic, đặt `no_traffic_interval: 2s`. Ba route demo retry một lần khi connect-failure, tránh host vừa thử và đặt tối đa 5 lần **chọn host** cho retry. Con số 5 không phải số request retry. Tuyến affinity ghi đè header lấy địa chỉ peer trực tiếp không kèm port, dùng giá trị đó để băm và đưa vào phản hồi quan sát. Cấu hình không khai báo outlier detection. TCP check chứng minh cổng nhận kết nối, probe REST riêng kiểm tra ứng dụng trả phản hồi đúng. [Envoy routes](envoy/envoy.yaml#L20) · [Envoy clusters](envoy/envoy.yaml#L166)

### 4.3 TLS, HTTP/2, Keep-Alive và gRPC

- HTTPS REST dùng listener nội bộ 443, TLS kết thúc ở proxy rồi chuyển HTTP đến Express. Nginx bật `http2 on`, đặt upstream HTTP/1.1 và xóa header Connection trên tuyến HTTPS. HAProxy công bố ALPN `h2,http/1.1`, Envoy có ALPN và TLS context riêng. [Nginx](nginx/nginx.conf#L10) · [HAProxy](haproxy/haproxy.cfg#L53) · [Envoy](envoy/envoy.yaml#L82)
- gRPC TLS trên listener 9443 dùng Nginx `grpc_pass grpc://grpc_backends`, HAProxy `proto h2`, Envoy `http2_protocol_options: {}` đến 50051. k6 giữ channel theo VU khi kết nối thành công, tái kết nối sau lỗi, dùng timeout 5 s cho connect và invoke. Chứng chỉ tự ký được xác minh bởi verifier Node. Workload k6 TLS bật `insecureSkipTLSVerify`. [Nginx](nginx/nginx.conf#L25) · [HAProxy](haproxy/haproxy.cfg#L57) · [Envoy](envoy/envoy.yaml#L124) · [k6 gRPC script](benchmark/grpc-unary.js#L10)
- Keep-Alive ON/OFF thay đổi `noConnectionReuse` của k6 trên đoạn client → proxy. `noVUConnectionReuse: false` giữ nguyên. Hai nhánh gọi cùng API và nghỉ 50 ms mỗi vòng. Tái sử dụng kết nối trên đoạn proxy → backend phụ thuộc cấu hình/default của proxy. [Script Keep-Alive](benchmark/keep-alive.js#L5)

## 5. Kiểm thử chức năng và minh chứng

| Mục | Quy trình quan sát / lệnh | Bằng chứng và mức xác nhận |
|---|---|---|
| REST trực tiếp và trạng thái | Probe `/api` trên 3001/3002 và 8080–8082, đối chiếu JSON.port | `dashboard/runtime-check.json` và `runtime-upgrade-check.json` ghi HTTP 200 cho cả năm thành phần. `docs/verification.md` ghi smoke cũ cho backend trực tiếp. |
| RR | Dashboard Demo chọn proxy/Round Robin và gửi nhiều request trên một kết nối, hoặc quy trình mục B trong `docs/DEMO-COMMANDS.md` | RUN chính thức xác nhận tuyến tải default thành công. Các counter gRPC xác nhận cả hai backend trên cả ba proxy, xem mục 6. REST k6 chỉ check HTTP 200, thiếu log phân phối từng request để kết luận chuỗi luân phiên. |
| WRR | Chọn WRR hoặc `/api/wrr`, đếm JSON.port với cả hai backend khỏe. `node .\tools\test-least.cjs` có assertion 6/2 với tám request trong lab fixture | Cấu hình và assertion hiện có. Chưa tìm thấy log chạy thật lưu riêng cho từng proxy. |
| Least | `node .\tools\test-least.cjs` tạo Compose lab riêng, giữ backend fixture bận, so phân phối với RR và quan sát failover | Kịch bản có assertion và dòng output cho từng proxy. Chưa tìm thấy bản ghi output thật. Dùng thử nghiệm đồng thời vì request tuần tự khó phân biệt Least với RR. |
| IP Hash | `node .\tools\test-iphash.cjs` dùng bốn client Docker có IP khác nhau, đối chiếu mapping trước lỗi, trong lỗi và sau phục hồi | Kịch bản xác nhận IP nguồn thực và kiểm tra ánh xạ. Chưa tìm thấy log chạy thật định lượng mức giữ mapping cho từng proxy. Demo từ Dashboard loopback chỉ đại diện nguồn IP quan sát được. |
| HTTP/2, gRPC | `node .\tools\verify.cjs` hoặc bằng chứng benchmark đã lưu | Ba log `*-http2.log` và JSON ghi checks HTTP/2/payload. Ba log `*-grpc.log` và JSON ghi status/payload/counter của hai backend. Chưa tìm thấy log độc lập của verifier có xác minh chuỗi tin cậy TLS và binary validation. |

Các test Docker lab riêng có bước tạo và dọn Compose stack. Đọc script trước khi chạy trên máy có cổng/container lab được sử dụng; các lệnh trên là quy trình tái lập, chưa được chạy trong lần rà soát.

**Failover và Recovery:** Nginx theo lỗi request và thời gian loại tạm. HAProxy và Envoy theo TCP check và ngưỡng hồi phục cấu hình. Với từng proxy, lấy chuỗi baseline `/api` đủ hai backend, trong Dashboard dùng Health Check & Failover hoặc quy trình E tại `docs/DEMO-COMMANDS.md`, dừng một backend, gửi nhiều request qua đúng proxy và lưu cả HTTP lỗi trong cửa sổ hội tụ. Khởi động lại backend, xác minh REST trực tiếp của cả hai và gửi tiếp qua proxy để thấy hai backend quay lại phân phối. Lệnh cứu hộ tại thư mục gốc là `docker compose start backend-1 backend-2`. Endpoint Recovery của Dashboard xác nhận hai backend trực tiếp và giải phóng lease, cần thêm chuỗi request qua từng proxy nếu muốn chứng minh tái nhập pool.

| Proxy | Failover REST | Recovery REST |
|---|---|---|
| Nginx | Có cấu hình thụ động và kịch bản quan sát. Chưa thấy log thật lưu theo proxy để chấm PASS. | Chưa thấy chuỗi phản hồi qua proxy sau phục hồi được lưu. |
| HAProxy | Có active TCP check và kịch bản quan sát. Chưa thấy log thật lưu theo proxy để chấm PASS. | Chưa thấy chuỗi phản hồi qua proxy sau phục hồi được lưu. |
| Envoy | Có active TCP check và kịch bản quan sát. Chưa thấy log thật lưu theo proxy để chấm PASS. | Chưa thấy chuỗi phản hồi qua proxy sau phục hồi được lưu. |

`dashboard/failover.test.cjs` xác nhận luồng điều khiển ở cấp test với Docker/probe thay thế, gồm lỗi và bảo vệ cạnh tranh. Các workload chính thức năm container running, nên không dùng 15/15 PASS để suy ra ảnh hưởng khi dừng backend. Evidence và ảnh ở mục 11.

## 6. Benchmark lịch sử ngày 15/11/2026

Nguồn duy nhất cho các bảng mục 6 và 7 là [thư mục RUN chính thức](dashboard/results/web-full-2026-11-15T14-13-23-595Z-106fae93/). Metadata và `runs.json` khớp nhau cho đủ 15 tổ hợp duy nhất. Đã kiểm tra từng summary có count dương, checks thành công, số checks lỗi bằng 0, tỷ lệ lỗi bằng 0 và không có threshold fail. Tất cả record có exit code 0, 10 VUs, 30s và `resourceStatus: COMPLETE`. SHA-256 bốn script hiện tại khớp các giá trị metadata. RUN ghi image ID và tag, nhưng thiếu snapshot/hash cấu hình bind-mount để xác nhận byte-for-byte các file proxy lúc chạy.

Thời gian metadata từ 14:13:23.596 đến 14:21:01.580 UTC ngày 15/11/2026, tương ứng 21:13:23.596–21:21:01.580 giờ Việt Nam. Thứ tự tuần tự Nginx → HAProxy → Envoy, trong mỗi proxy là HTTP/2 → gRPC → REST → Keep-Alive ON → OFF. Có 450 giây tải cấu hình, cộng preflight/overhead. Các tuyến mặc định theo RR. Đây là tải cố định theo VU, mỗi VU lặp khi hoàn tất vòng trước.

| Workload | Đích và điều kiện kiểm tra |
|---|---|
| `rest` | HTTP 8080–8082, `GET /api`, check 200, không sleep, không khai báo k6 threshold. |
| `keepalive-on` | Cùng REST, `KEEP_ALIVE=on`, reuse phía k6, sleep 0.05 s, check 200, không khai báo threshold. |
| `keepalive-off` | Cùng REST, `KEEP_ALIVE=off`, tắt reuse phía k6, sleep 0.05 s, check 200, không khai báo threshold. |
| `http2` | HTTPS 8440–8442, `GET /api`, không sleep, check 200, `HTTP/2.0`, payload REST. Threshold `checks: rate==1`, `workload_errors: rate==0`, `http_req_failed: rate==0`. |
| `grpc` | TLS 9440–9442, `benchmark.GreeterService/SayHello`, `name=benchmark`, không sleep, tái sử dụng channel theo VU, check gRPC OK và payload. Threshold `checks: rate==1`, `workload_errors: rate==0`, cả hai `backend_*_responses: count>0`. |

| Proxy | Workload | Trạng thái | Request/RPC | RPS/RPC mỗi giây | Avg ms | Median ms | P90 ms | P95 ms | P99 ms | Lỗi |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| nginx | http2 | PASS | 148831 | 4960.700 | 1.875 | 1.657 | 2.292 | 2.763 | N/A | 0,000% |
| nginx | grpc | PASS | 93353 | 3111.555 | 3.017 | 2.776 | 3.876 | 4.412 | N/A | 0,000% |
| nginx | rest | PASS | 160739 | 5357.654 | 1.758 | 1.640 | 2.228 | 2.715 | N/A | 0,000% |
| nginx | keepalive-on | PASS | 5670 | 188.900 | 2.400 | 2.318 | 3.140 | 3.393 | N/A | 0,000% |
| nginx | keepalive-off | PASS | 5510 | 183.582 | 3.458 | 3.451 | 4.242 | 4.614 | N/A | 0,000% |
| haproxy | http2 | PASS | 144753 | 4824.715 | 1.932 | 1.708 | 2.344 | 2.797 | N/A | 0,000% |
| haproxy | grpc | PASS | 89315 | 2976.581 | 3.171 | 2.899 | 4.405 | 4.910 | N/A | 0,000% |
| haproxy | rest | PASS | 144184 | 4805.848 | 1.974 | 1.692 | 2.706 | 2.929 | N/A | 0,000% |
| haproxy | keepalive-on | PASS | 5660 | 188.556 | 2.515 | 2.423 | 3.298 | 3.613 | N/A | 0,000% |
| haproxy | keepalive-off | PASS | 5494 | 182.888 | 3.733 | 3.511 | 4.802 | 5.257 | N/A | 0,000% |
| envoy | http2 | PASS | 133381 | 4445.737 | 2.117 | 2.182 | 2.763 | 2.872 | N/A | 0,000% |
| envoy | grpc | PASS | 91626 | 3053.891 | 3.094 | 2.916 | 3.971 | 4.436 | N/A | 0,000% |
| envoy | rest | PASS | 143936 | 4797.552 | 1.987 | 1.770 | 2.404 | 2.799 | N/A | 0,000% |
| envoy | keepalive-on | PASS | 5640 | 187.904 | 2.693 | 2.680 | 3.416 | 3.710 | N/A | 0,000% |
| envoy | keepalive-off | PASS | 5480 | 182.465 | 3.809 | 3.775 | 4.657 | 4.960 | N/A | 0,000% |

- HTTP lấy `http_reqs.count/rate` và `http_req_duration`; gRPC lấy `unary_requests.count/rate` và `grpc_req_duration`. Counter rate do k6 báo, dùng thời gian thực của test. Giá trị có thể lệch nhẹ so với chia count cho đúng 30 s. Counter unary tăng trước connect/invoke, do đó tính lần thử kể cả lỗi connect. `grpc_req_duration` chỉ có khi phát sinh mẫu RPC.
- Latency dùng ms. Avg là trung bình mẫu, median là phân vị 50%, P90/P95 là phân vị 90%/95%. `http_req_duration` gồm sending + waiting + receiving; connect/TLS nằm ở metric khác. Không dùng latency này để kết luận trực tiếp chi phí handshake. P99 là N/A do RUN export `avg,min,med,max,p(90),p(95)` và không lưu phân vị đó trong summary. Dấu chấm ở các cột số là dấu thập phân.
- Lỗi HTTP REST/Keep-Alive lấy `http_req_failed.value`. HTTP/2 và gRPC lấy `workload_errors.value` theo logic script; HTTP/2 còn có ngưỡng riêng cho `http_req_failed`. Rate dạng tỷ phần được nhân 100 để hiện %. Với legacy export, threshold có boolean `false` nghĩa là không fail; trường `fails` bên trong Rate lỗi đếm mẫu đánh giá false của metric. Đọc cùng định nghĩa metric, khác với `checks.fails`. [k6 built-in metrics](https://grafana.com/docs/k6/latest/using-k6/metrics/reference/) · [Dashboard normalization](dashboard/results.cjs#L11)
- RPC thành công theo Backend 1 / Backend 2 lần lượt là **46 677 / 46 676** trên Nginx, **44 657 / 44 658** trên HAProxy, **45 816 / 45 810** trên Envoy. Tổng từng cặp khớp counter unary trong bảng.
- REST: Nginx có throughput lớn nhất và P95 thấp nhất trong RUN này. HAProxy nhỉnh hơn Envoy về throughput REST, còn Envoy có P95 thấp hơn HAProxy. HTTP/2 và gRPC cũng ghi throughput và P95 tốt nhất ở Nginx trong từng workload; gRPC Envoy đứng giữa Nginx và HAProxy theo hai chỉ số đó.
- Keep-Alive ON có throughput cao hơn và avg/P95 thấp hơn OFF ở cả ba proxy. Khoảng nghỉ 50 ms cùng 10 VUs giới hạn lý tưởng khoảng 200 vòng/giây khi bỏ qua chi phí request và vòng lặp. Vì vậy khoảng 182–189 RPS của các bài này không thể dùng để ước lượng sức chứa tối đa của proxy.
- REST, HTTP/2 và gRPC khác giao thức, payload, kiểm tra giữa client/proxy và đường xử lý upstream. HTTP/2 so với REST có biến TLS đồng thời. Những khác biệt này giới hạn suy luận nhân quả chỉ từ RPS hoặc P95.

**RUN lịch sử:** `benchmark/results/run-20261108-214448-206-b8432507/` có 15 kết quả riêng ngày 08/11/2026. `local-*` là smoke trực tiếp cũ, các JSON rời ghép theo nhóm legacy và `dashboard/results/web-2026-11-21T14-08-05-985Z-5fcb42ce` là RUN web khác. Không hàng nào ở bảng trên dùng các nguồn đó.

## 7. Theo dõi tài nguyên

Dashboard dùng Docker Engine API cục bộ, query `/v{version}/containers/{container}/stats?stream=false&one-shot=true`, xác định tên từ danh sách proxy cố định. Cửa sổ theo tiến trình k6 của từng bài, khoảng mẫu 1000 ms và có jitter. CPU bằng delta CPU container chia delta CPU hệ thống, nhân số CPU online và 100. 100% tương ứng một lõi, do đó có mức trên 100%. Mẫu đầu dùng làm baseline CPU, có thể vẫn có RAM. RAM working-set ước tính bằng usage trừ inactive file cache (`total_inactive_file` cho cgroup v1, `inactive_file` cho v2) và chia 1 048 576 ra MiB. Bộ đọc nhận diện raw usage khi thiếu cache và tính average/max trên các giá trị hợp lệ. [Monitor](dashboard/resource-monitor.cjs#L29) · [Docker Stats](https://docs.docker.com/reference/cli/docker/container/stats/) · [Docker Engine API](https://docs.docker.com/reference/api/engine/)

Bảng lấy từ summary schema 2 và đã gọi validator của repo để đối chiếu lại theo mẫu gốc. Mỗi bài có **31 bản ghi**, gồm **30 giá trị CPU** và **31 giá trị RAM** hợp lệ. Mọi mẫu RAM trong RUN dùng basis `usage-minus-inactive-file`. CPU peak/RAM peak là max tại thời điểm lấy mẫu. Phạm vi không bao gồm CPU/RAM của k6, Docker VM, host tổng thể, hay hai backend.

| Proxy–workload | CPU TB % | CPU đỉnh % | RAM TB MiB | RAM đỉnh MiB | Mẫu CPU / RAM |
|---|---:|---:|---:|---:|---:|
| nginx-http2 | 70.052 | 74.199 | 8.482 | 9.141 | 30 / 31 |
| nginx-grpc | 71.904 | 76.172 | 9.256 | 9.906 | 30 / 31 |
| nginx-rest | 61.751 | 65.627 | 8.584 | 8.867 | 30 / 31 |
| nginx-keepalive-on | 2.698 | 3.313 | 8.659 | 9.289 | 30 / 31 |
| nginx-keepalive-off | 3.866 | 4.311 | 8.252 | 9.348 | 30 / 31 |
| haproxy-http2 | 150.356 | 157.463 | 101.362 | 101.953 | 30 / 31 |
| haproxy-grpc | 184.607 | 194.670 | 101.834 | 102.465 | 30 / 31 |
| haproxy-rest | 121.156 | 130.503 | 102.115 | 102.586 | 30 / 31 |
| haproxy-keepalive-on | 6.368 | 7.054 | 102.039 | 102.621 | 30 / 31 |
| haproxy-keepalive-off | 17.735 | 23.266 | 102.509 | 103.438 | 30 / 31 |
| envoy-http2 | 155.472 | 159.758 | 26.308 | 26.574 | 30 / 31 |
| envoy-grpc | 208.320 | 215.182 | 26.830 | 27.371 | 30 / 31 |
| envoy-rest | 172.240 | 178.361 | 27.271 | 27.398 | 30 / 31 |
| envoy-keepalive-on | 9.046 | 9.810 | 27.256 | 28.078 | 30 / 31 |
| envoy-keepalive-off | 12.249 | 12.826 | 28.678 | 29.805 | 30 / 31 |

Ví dụ kiểm tra tức thời trên máy có Engine chạy, tại thư mục gốc lab.

```powershell
docker stats --no-stream nginx-lb haproxy-lb envoy-lb backend-1 backend-2
```

Lệnh trên có thể đọc cả backend tại thời điểm quan sát. RUN chính thức chỉ lưu mẫu proxy đang chạy workload. Đỉnh thoáng qua có thể lọt giữa hai mẫu. So sánh tài nguyên cần cùng workload, cùng phạm vi và phương pháp lấy mẫu, chú ý ảnh hưởng tải nền và thuật toán scheduling. Không có số liệu backend gốc để điền bảng.

## 8. Dashboard

Node HTTP server cục bộ phục vụ frontend HTML/CSS/JavaScript tĩnh từ `dashboard/public/`. `navigation.js`, `preferences.js`, `i18n.js` quản lý trang, VI/EN, giao diện sáng/tối. `demo.js` đọc NDJSON, `failover.js` cập nhật demo tình trạng container, `benchmark.js` điều khiển job, `app.js` dựng báo cáo/so sánh, `resources.js` dựng biểu đồ tài nguyên, `results-management.js` thao tác Trash. Năm trang là Tổng quan, Lý thuyết, Demo hệ thống, Benchmark và Nhóm thực hiện. Trang Lý thuyết minh họa cơ chế. Demo thuật toán gửi HTTP thật và đọc `JSON.port`. Failover thực hiện dừng/khởi động backend thật khi có Docker Engine.

| API | Xử lý |
|---|---|
| GET `/api/status` | Probe các cổng cố định, phân loại Online/Offline/Unknown dựa vào HTTP và identity. |
| POST `/api/demo-stream/{nginx,haproxy,envoy}` | Kiểm tra thuật toán, count, speed, gửi probe tuần tự và trả NDJSON. API `/api/round-robin/{proxy}` hỗ trợ demo RR dạng cũ. |
| GET `/api/failover/status` và POST `/api/failover/{stop,restore,recovery,requests}` | Kiểm tra Docker và backend HTTP, dừng một backend, khởi động lại, xác nhận recovery, hoặc thu chuỗi kết quả qua proxy. |
| GET `/api/benchmark/{config,status}` và POST `/api/benchmark/{start,stop}` | Kiểm tra khả năng thực thi, bắt đầu hoặc dừng child process, theo dõi tiến trình và log. Web runner chạy một workload cho một hoặc nhiều proxy, tuần tự. |
| GET `/api/results`, GET `/api/results/trash`, POST `/api/results/{trash,restore}` | Đọc RUN, chuyển RUN đủ điều kiện vào Trash và phục hồi khi không trùng đích. |
| GET `/api/export.csv` | Xuất snapshot theo RUN và workload đang chọn. |

`results.cjs` đọc schema legacy và dạng `values`. Reader ghép bằng cặp proxy/workload, lấy trạng thái từ exit code, checks, errors và threshold, hiển thị FAIL hoặc N/A theo bằng chứng. UI hiển thị throughput, avg, P95, tỷ lệ lỗi, bảng, biểu đồ, xếp hạng và đối chiếu cặp proxy trong phạm vi lựa chọn. Biểu đồ tài nguyên phân theo proxy/workload và xử lý giá trị thiếu. RUN chính thức ghim ưu tiên, protected ID so không phân biệt hoa thường. RUN lịch sử cũng được bảo vệ theo chính sách. File CSV dùng số liệu reader, còn median/P90 ở bảng mục 6 đọc trực tiếp summary. [Reader](dashboard/results.cjs#L11) · [Policy](dashboard/benchmark-policy.cjs) · [UI](dashboard/public/app.js)

Bảo vệ thao tác gồm bind loopback, Host/Origin hợp lệ, header action, JSON/body và allowlist. Backend gRPC/REST và proxy có cổng Compose publish riêng. Bảo vệ Dashboard chỉ áp dụng HTTP server này. Demo và benchmark có cơ chế busy/khóa. Failover kiểm tra container thuộc dự án Compose, sức khỏe backend còn lại, giới hạn dừng một backend và giữ lease khi kết quả stop chưa rõ. Recovery kiểm tra cả hai backend trả đúng HTTP trước khi mở khóa. Storage xử lý path/symlink, trùng đích, RUN đang chạy và protected ID. Runner có metadata, log, timeout, cancel và ID mới, giữ bằng chứng phần đã chạy. Tình trạng lỗi Docker Stats tách khỏi PASS hiệu năng. [Server](dashboard/server.cjs#L74) · [Failover](dashboard/failover.cjs#L78) · [Storage](dashboard/result-storage.cjs) · [Runner web](dashboard/benchmark-runner.cjs)

Full runner là luồng riêng `dashboard/run-full-benchmark.ps1`, có `-CheckOnly` để preflight, và yêu cầu nhập `RUN` khi chạy thật. Preflight kiểm tra k6, 5 container, các endpoint/ALPN và Docker Stats. Full RUN success cần đủ hiệu năng và dữ liệu tài nguyên. Runner cũ `benchmark/run.ps1` ghi RUN lịch sử theo cấu trúc khác. [Full runner](dashboard/full-benchmark-runner.cjs) · [Dashboard guide](docs/DASHBOARD-GUIDE.md)

`dashboard/TEST-REPORT.md` lưu các mốc **7/7, 11/11, 19/19, 27/27, 38/38, 45/45 và 50/50 PASS** khi triển khai từng nhóm tính năng. Có test parser/CSV/UI, demo stream, k6 fixture, Trash, monitor Docker giả lập, full-suite, pin/protection. Manifest hiện tại còn chạy `navigation.test.cjs`, `failover.test.cjs` và `comparison.test.cjs`, tổng cộng 13 test được khai báo ở ba file này. Mốc 50/50 chỉ phản ánh lần được lưu trong TEST-REPORT. Chưa xác nhận kết quả chạy toàn bộ suite ở HEAD hiện tại. Lệnh tái lập từ root là `npm.cmd --prefix .\dashboard test`. Các test có thể dùng fixture/thư mục tạm, một số có probe thật, nên lần rà soát chỉ đọc báo cáo và mã test. [Test report](dashboard/TEST-REPORT.md) · [Test manifest](dashboard/package.json#L7)

## 9. Ứng dụng thực tế và phản biện

- **Nút thắt:** proxy có thể chạm CPU vì TLS, parse HTTP hoặc logging; RAM vì buffering, connection state và queue; quota socket/file descriptor, ephemeral port/TIME_WAIT hoặc NIC vì số kết nối và băng thông. Backend có thể nghẽn Node event loop, CPU, pool I/O hoặc database khi mở rộng sang ứng dụng thật. Client k6 và Docker VM cũng phải tranh CPU cùng proxy/backend trong lab một máy. Cần đo theo tầng trước khi quy lỗi cho một proxy.
- **Layer 4:** dùng cân bằng dựa trên kết nối/luồng khi cần chuyển TCP/UDP, preserve payload và có thể TLS passthrough. Ví dụ TCP cho giao thức ứng dụng riêng cần byte stream tin cậy, UDP cho DNS hoặc truyền thời gian thực khi ứng dụng tự xử lý mất gói. HTTP/3 dùng QUIC trên UDP và có ngữ nghĩa HTTP riêng. TCP health check upstream trong lab là phương pháp kiểm tra, còn request routing của lab ở Layer 7.
- **Layer 7:** dùng khi cần đọc HTTP path, host, header, định tuyến RPC, kết thúc TLS hoặc áp dụng chính sách theo request. HTTP phù hợp lab hoặc mạng kiểm soát. HTTPS dùng khi cần mã hóa/xác thực kênh. gRPC phù hợp API kiểu RPC với hợp đồng protobuf, đặc biệt giao tiếp nội bộ. Lab đo Unary, chưa đo streaming, HTTP/3, UDP forwarding hoặc TCP balancing.
- **Chọn proxy:** Nginx phù hợp khi web server, static assets và reverse proxy HTTP nằm chung một điểm triển khai; HAProxy phù hợp khi cân bằng TCP/HTTP và tùy chỉnh routing, timeout, health checks là trọng tâm; Envoy phù hợp môi trường dịch vụ động, gRPC và nhu cầu tích hợp control plane/xDS. Các khả năng sản phẩm cần đánh giá theo cấu hình triển khai cụ thể. Ba proxy ở đây dùng cấu hình file tĩnh và chia sẻ backend. [Nginx load balancing](https://nginx.org/en/docs/http/load_balancing.html) · [HAProxy configuration](https://www.haproxy.com/documentation/haproxy-configuration-tutorials/) · [Envoy architecture](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/arch_overview)
- **Giới hạn chịu tải:** 10 VUs cố định với một bài cho mỗi tổ hợp không tìm điểm bão hòa, chưa có đường cong trước/sau ngưỡng. Threshold chủ yếu kiểm tra correctness, chưa định SLA p99 hoặc ngưỡng tăng latency. CPU proxy cao theo thang mỗi lõi không tự chứng minh bão hòa host. Để phát biểu về giới hạn cần tăng tải từng mức, đo offered/achieved rate, độ trễ đuôi, lỗi, CPU saturation, backlog, mạng và chất lượng backend.

## 10. Hạn chế và hướng phát triển

1. Môi trường một máy chia sẻ CPU, bộ nhớ, kernel/virtualization và mạng. Tách máy phát tải, máy proxy và backend để đo ảnh hưởng mạng, hỗ trợ tái lập và ghi cấu hình quota Docker, CPU/RAM, OS, binary/digest cùng snapshot config.
2. RUN có thứ tự cố định, chưa random hóa và một mẫu thực nghiệm mỗi tổ hợp. Bổ sung warm-up, tăng tải theo bậc, stress/soak test, nhiều lần lặp với thứ tự cân bằng và khoảng tin cậy. Chọn SLA trước khi đo, lưu phân vị đuôi nếu cần. Bài Keep-Alive có pacing riêng.
3. Mở rộng topology có nhiều host và nhiều replica proxy, VIP/health-check upstream ngoài proxy hoặc cơ chế failover phù hợp. Đo RTO, số lỗi trong chuyển đổi, tình huống mất proxy/host/backend và phục hồi.
4. Thêm lab TCP/UDP L4 riêng để so theo byte/s, connection/s hoặc packet/s, tách tác động TLS termination. Mở rộng gRPC streaming, kích thước payload và lỗi có kiểm soát.
5. Bổ sung quan sát Prometheus/Grafana với metric proxy/backend/host và thông tin load generator, đồng bộ thời gian, kết hợp request metrics và hạ tầng Docker. Các hướng trên là đề xuất tương lai.

## 11. Đối chiếu tài liệu và danh mục minh chứng

| Nguồn | Điều chỉnh khi đưa vào báo cáo |
|---|---|
| `README.md:38–78` | Mô tả Envoy Least Request chọn trong tập endpoint lấy mẫu là mô tả khái quát. Cấu hình hiện tại ở `envoy/envoy.yaml:220–239` đặt `FULL_SCAN`, cần ghi đúng chế độ thực tế. Mục README về RUN chính thức và REST phù hợp dữ liệu. |
| `docs/chapter4-results.md:5–25`, `docs/verification.md:1–9` | Cụm từ “chính thức” trong tài liệu 08/11 phản ánh mốc cũ. Chương kết quả hiện tại phải trích RUN 15/11 và dán đúng bảng mục 6–7. Smoke trực tiếp backend và test fixture có phạm vi riêng. |
| `docs/verification.md:17–34`, `docs/DEMO-COMMANDS.md:343–347` | Các ghi chú Docker CLI vắng là bối cảnh lần soạn trước. CLI hiện được nhận diện, Engine Linux chưa kết nối được vì thiếu named pipe. Kết quả 15/11 chứng minh đã chạy workload ở thời điểm RUN. |
| `docs/http2-grpc.md:22–36,75–104` | Các hướng dẫn runner lịch sử và yêu cầu k6 áp dụng cho việc tạo benchmark. Dashboard đọc thư mục RUN sẵn có mà không cần phát tải. Chương phương pháp nên phân biệt runner PowerShell lịch sử với full-suite Dashboard. |
| `docs/DASHBOARD-GUIDE.md:9,289–297`, `dashboard/TEST-REPORT.md:3–17` | “30 mẫu hợp lệ” là `validSamples/cpuSamples`. Có 31 mẫu RAM mỗi bài. Mốc 50 test là lịch sử, manifest đã có thêm navigation/failover/comparison. |
| `Tài Liệu/LenhChayCode.txt` | Lệnh `benchmark` từ PowerShell profile là thiết lập cá nhân, dùng runner trong repo khi mô tả tái lập. Tránh start hai server Node host đồng thời với Compose mapping chuẩn. |
| Sơ đồ ảnh cục bộ | Ghi network theo Compose mặc định và thêm tuyến TLS HTTP/2/gRPC. Ảnh hiện có phù hợp minh họa riêng luồng REST sau khi sửa chú thích. |

### 11.1 Ảnh và log có thể dẫn trong Word

| Đường dẫn từ thư mục gốc | Nội dung và cách dùng |
|---|---|
| `Tài Liệu/63d90ea6-5003-4f1e-b1d4-317e9626320f.png` | Sơ đồ ba proxy và hai backend qua HTTP 8080–8082. Hình ghi `loadbalancer-net`, trong khi Compose dùng network mặc định. Chỉ minh họa REST. |
| `Tài Liệu/799132b3-ddbe-440d-8335-cb0fa2d56eba.png` | Hình 4.1 về Nginx RR trên 8080 và hai backend. Cùng lưu ý tên network và phạm vi REST. |
| `Tài Liệu/00.-Newest_DLU-Logo_EN-1.png`, `dashboard/public/dlu-logo.png` | Logo trường để trình bày, không có giá trị minh chứng kiểm thử. |
| `dashboard/results/web-full-2026-11-15T14-13-23-595Z-106fae93/{nginx,haproxy,envoy}-{http2,grpc,rest,keepalive-on,keepalive-off}.log` | Log console k6 từng bài. Chọn đoạn checks HTTP/2, status/payload gRPC và counter hai backend, kèm RUN ID và tên proxy. |
| Cùng RUN, `runs.json`, `metadata.json`, `*-*.json`, `resource-metrics.json` | Minh chứng trực tiếp cho bảng số liệu, thời gian, cấu hình workload, trạng thái và mẫu tài nguyên. |
| `dashboard/runtime-check.json`, `dashboard/runtime-upgrade-check.json`, `dashboard/TEST-REPORT.md` | Trạng thái HTTP đã ghi và báo cáo test Dashboard. Ảnh kiến trúc phía trên là sơ đồ. Chưa tìm thấy ảnh PNG/JPG riêng chụp runtime, test thuật toán hoặc failover trong các đường dẫn dự án đã rà soát. |

### 11.2 Thông tin còn thiếu tại lần rà soát 11/12

- CPU, RAM, hệ điều hành/build host khi tạo RUN, quota Docker VM, băng thông và tải nền tại thời điểm đo.
- Phiên bản binary/digest phân phối chính xác của Nginx, HAProxy và Envoy; backend Node patch; snapshot cấu hình proxy lúc đo. Metadata có tag và image ID để truy vết trên máy còn lưu image.
- P99, mẫu CPU/RAM backend và host, số lần lặp độc lập, warm-up riêng, kết quả load ramp đến bão hòa. Cần nguồn gốc mới nếu báo cáo muốn đưa các chỉ số này.
- Log chạy thật của WRR/Least/IP Hash, thời gian hội tụ/lỗi chuyển đổi và phục hồi từng proxy, kết quả binary/config validation/verifier độc lập và kết quả toàn bộ test Dashboard tại HEAD hiện tại.
- Các tệp Word/PDF/slide ngoài Git chỉ được nhận diện trong danh mục cục bộ. Đối chiếu kỹ thuật ở đây dựa trên mã, cấu hình, tài liệu văn bản và artifacts thực nghiệm của repository.

### 11.3 Nguồn tham khảo chính thức

- Triển khai container, network mặc định và thống kê container. [Docker Compose networking](https://docs.docker.com/compose/how-tos/networking/) · [Docker Stats](https://docs.docker.com/reference/cli/docker/container/stats/)
- Nginx upstream, HTTP reverse proxy và gRPC. [Upstream module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html) · [Proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html) · [gRPC module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html)
- Thuật toán, DNS, health checks và timeout của HAProxy/Envoy. [HAProxy Configuration Manual](https://docs.haproxy.org/) · [Envoy upstream load balancing](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/load_balancing/load_balancers) · [Envoy health checking](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/health_checking)
- API REST, gRPC và protobuf. [Express API](https://expressjs.com/en/5x/api.html) · [gRPC core concepts](https://grpc.io/docs/what-is-grpc/core-concepts/) · [Proto3](https://protobuf.dev/programming-guides/proto3/)
- Benchmark options, metrics và kịch bản. [k6 options](https://grafana.com/docs/k6/latest/using-k6/k6-options/reference/) · [k6 metrics](https://grafana.com/docs/k6/latest/using-k6/metrics/reference/) · [k6 scenarios](https://grafana.com/docs/k6/latest/using-k6/scenarios/)

## 12. Kiến trúc, môi trường và phạm vi chốt tháng 12

**Cụm gốc.** Windows chạy Docker Desktop với ba reverse proxy Layer 7 và hai backend Node.js/Express. Client chọn một LB trong từng lượt. Ba LB dùng chung hai backend. Dashboard Node.js trên loopback 5173 đọc kết quả đã lưu, theo dõi trạng thái và điều khiển demo. REST dùng 8080–8082, HTTP/2 qua TLS dùng 8440–8442, gRPC Unary qua TLS dùng 9440–9442. Các backend phục vụ REST tại 3001/3002 và gRPC h2c nội bộ tại 50051. Các ma trận tháng 12 chỉ đo GET /api.

**Thuật toán và phục hồi.** Tuyến mặc định dùng Round Robin. /api/wrr dùng trọng số 3 và 1. /api/least chọn theo số kết nối trên Nginx, HAProxy và số yêu cầu đang xử lý trên Envoy. /api/iphash dùng IP Hash, balance source hoặc Ring Hash theo cấu hình từng LB. Với REST, Nginx dùng kiểm tra thụ động max_fails=3 và fail_timeout=5s. HAProxy dùng check inter 2s fall 3 rise 2. Envoy kiểm tra TCP mỗi 2 giây, timeout 2 giây, ngưỡng lỗi 3 và phục hồi 2. Dashboard có thể điều khiển dừng và khởi động lại backend trong demo Failover. Các ngưỡng là cấu hình, không phải số giây hội tụ đã đo. Kiểm tra TCP chưa chứng minh ứng dụng trả đúng payload.

**Cụm WRR tách riêng.** Ubuntu → LB trên cổng 18080–18082 → hai Node.js trên cổng nội bộ 3001/3002 → Redis chung. Client dùng 13001/13002 để kiểm tra trực tiếp. Compose riêng tái sử dụng cấu hình proxy và image backend nền. Redis chỉ nối mạng store nội bộ, dùng AOF và volume riêng. Không đưa Redis vào kết quả đo hiệu năng của cụm gốc.

| Thành phần | Minh chứng tháng 12 |
|---|---|
| Host | Windows 11 Home Single Language 10.0.26300, Intel Core i7-13650HX, 20 CPU logic, RAM vật lý hệ điều hành ghi nhận 24.283,87 MiB |
| VM | Ubuntu VMware bridged, Linux 7.0.0-48-generic, 4 vCPU, cấu hình dự kiến 2 GB, hệ điều hành ghi nhận 1.594 MiB, Python 3.14.4 |
| Đường truyền | Windows gọi IP LAN của chính host, Ubuntu gọi qua mạng bridged. Hai client và Docker chia sẻ tài nguyên laptop |
| Bộ công cụ | k6 2.2.0 cùng commit 00a9a1b7f5 trên Windows và Ubuntu, điều phối Python qua SSH/SCP. Trước C, Ubuntu còn 1.127 MiB, swap dùng 0, Windows còn khoảng 3.407 MiB |
| Nguồn | metadata.json trong RUN-ID C, preflight, docker-compose.yml, compose.wrr.yaml và các tệp cấu hình trong nginx, haproxy, envoy |

## 13. Độ trễ và băng thông

Ping nền ngày 20/12 từ Ubuntu đến Windows nhận đủ 30/30 gói, mất 0%. RTT min/trung bình/max/mdev là 0,302/0,364/0,509/0,055 ms. Kiểm tra nhanh trước phiên 23/12 ghi nhận trung bình 0,358 ms, mất 0% theo nhật ký chuẩn bị. Hai lần kiểm tra độc lập. RTT ICMP khác thời gian xử lý yêu cầu HTTP.

Bảng dùng end.sum_received.bits_per_second của iperf3 chia 1.000.000. Mỗi lượt khoảng 30 giây. Chiều truyền dựa trên máy khởi tạo kết nối và cờ reverse.

| Tệp iperf3 (bỏ đuôi .json) | Chiều | Luồng | Mbit/s nhận |
| --- | --- | --- | --- |
| iperf3-ubuntu-to-windows-p4 | Ubuntu → Windows | 4 | 803,528 |
| iperf3-ubuntu-to-windows | Ubuntu → Windows | 1 | 594,033 |
| iperf3-windows-to-ubuntu-p2-direct | Windows → Ubuntu | 2 | 1,258 |
| iperf3-windows-to-ubuntu-p4-direct | Windows → Ubuntu | 4 | 2,446 |
| iperf3-windows-to-ubuntu-p4-retest01 | Windows → Ubuntu | 4 | 107,475 |
| iperf3-windows-to-ubuntu-p4 | Windows → Ubuntu | 4 | 4,474 |
| iperf3-windows-to-ubuntu | Windows → Ubuntu | 1 | 455,902 |

Các lượt Windows → Ubuntu biến động lớn, kể cả phép đo lại. Không chọn riêng giá trị lớn nhất làm băng thông cố định. Kiểu kết nối trực tiếp và reverse khác nhau. Chưa đủ bằng chứng gán biến động cho một nguyên nhân hay dùng iperf3 để suy ra trần RPS. Nguồn [bảng trích xuất](docs/network-baseline-20261220.csv) và benchmark/results/network-baseline/ trong kho gốc.

## 14. Hai ma trận REST chính thức

Mỗi bộ gồm 3 LB × 4 mức tải × 3 vòng, đủ 36 khóa duy nhất (LB, VUs, lần lặp). Mỗi lượt gồm warm-up riêng 5 giây, đo 30 giây với constant-vus và nghỉ 10 giây giữa các cặp, cộng thời gian điều phối. Luân phiên thứ tự LB. Bảng giữ toàn bộ WARN và FAILED, không cộng warm-up, thăm dò và chẩn đoán. Single phát toàn bộ tải từ Ubuntu. Multi chia đều tải cho Windows và Ubuntu, khởi động k6 ở trạng thái paused, hiệu chỉnh đồng hồ và tiếp tục tại đích UTC chung.

Single lấy RPS của k6. Multi chia tổng request cho khoảng từ lúc bắt đầu sớm nhất đến kết thúc muộn nhất của hai client. Thời điểm kết thúc ước lượng theo scenario.startTime cộng count/rate. Latency trung bình mỗi lượt có trọng số theo số mẫu. Bảng tổng dùng tổng request chia tổng thời gian đo và latency theo số mẫu. Bảng nhóm dùng trung bình ± SD mẫu của ba lần lặp. Mẫu sai HTTP được tính theo check khác 200. ABC đã gồm A, B và C.

| Bộ | Lượt | OK/WARN/FAILED | Request | HTTP 200 | Khác 200 | Lỗi % | RPS | Avg ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S | 36 | 34/0/2 | 5.098.785 | 5.098.783 | 2 | 0,00003923 | 4.717,24 | 18,881 |
| ABC | 36 | 26/4/6 | 4.750.580 | 4.750.566 | 14 | 0,00029470 | 4.393,80 | 20,287 |
| A | 18 | 15/2/1 | 2.307.523 | 2.307.521 | 2 | 0,00008667 | 4.270,64 | 6,849 |
| B | 9 | 7/0/2 | 1.241.347 | 1.241.343 | 4 | 0,00032223 | 4.592,65 | 21,571 |
| C | 9 | 4/2/3 | 1.201.710 | 1.201.702 | 8 | 0,00066572 | 4.441,10 | 44,765 |

S là Single ngày 20/12. A gồm 10 và 50 VUs, B gồm 100 VUs, C gồm 200 VUs ngày 23/12. Tất cả phiên ở trạng thái REVIEW. Đã đối chiếu 36 JSON k6 Single và 144 JSON Multi gồm warm-up. 576 dòng nhóm Single và 1.380 dòng nhóm Multi đã được kiểm tra. Hai lượt Single 032 và 034 Envoy 200 VUs có lỗi vẫn thuộc nhóm n = 3.

| VUs | LB | Single RPS | Multi RPS | Δ RPS % | Single ms | Multi ms | Δ ms % | Lỗi S/M |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 10 | nginx | 4.002,02 ± 335,75 | 4.307,98 ± 615,37 | 7,65 | 2,39 ± 0,21 | 2,19 ± 0,29 | -8,35 | 0/0 |
| 10 | haproxy | 3.826,52 ± 316,45 | 4.452,58 ± 663,03 | 16,36 | 2,50 ± 0,21 | 2,14 ± 0,35 | -14,45 | 0/0 |
| 10 | envoy | 3.648,65 ± 247,68 | 3.985,60 ± 553,04 | 9,23 | 2,63 ± 0,18 | 2,38 ± 0,31 | -9,41 | 0/0 |
| 50 | nginx | 5.508,11 ± 223,66 | 4.633,25 ± 559,58 | -15,88 | 8,90 ± 0,37 | 10,70 ± 1,34 | 20,29 | 0/0 |
| 50 | haproxy | 4.924,80 ± 342,67 | 3.811,31 ± 268,28 | -22,61 | 10,00 ± 0,66 | 12,95 ± 0,93 | 29,44 | 0/0 |
| 50 | envoy | 4.880,21 ± 213,90 | 4.433,30 ± 392,44 | -9,16 | 10,07 ± 0,45 | 11,14 ± 1,04 | 10,70 | 0/2 |
| 100 | nginx | 5.515,67 ± 269,48 | 5.059,44 ± 35,88 | -8,27 | 17,95 ± 0,90 | 19,57 ± 0,14 | 9,06 | 0/0 |
| 100 | haproxy | 4.744,22 ± 25,10 | 4.297,24 ± 61,87 | -9,42 | 20,87 ± 0,11 | 23,06 ± 0,33 | 10,51 | 0/0 |
| 100 | envoy | 4.911,25 ± 175,16 | 4.421,39 ± 172,42 | -9,97 | 20,17 ± 0,71 | 22,43 ± 0,88 | 11,22 | 0/4 |
| 200 | nginx | 5.194,49 ± 434,32 | 4.909,37 ± 177,60 | -5,49 | 38,38 ± 3,13 | 40,51 ± 1,50 | 5,55 | 0/0 |
| 200 | haproxy | 4.615,23 ± 78,52 | 3.928,38 ± 507,13 | -14,88 | 43,06 ± 0,74 | 51,24 ± 7,13 | 18,98 | 0/0 |
| 200 | envoy | 4.833,64 ± 233,69 | 4.485,46 ± 18,58 | -7,20 | 41,15 ± 2,04 | 44,33 ± 0,18 | 7,74 | 2/8 |

Δ = (Multi / Single − 1) × 100 theo trung bình nhóm. Ở 10 VUs, Multi cao hơn 7,65–16,36% về RPS nhưng SD lớn. Tại 50–200 VUs, RPS Multi thấp hơn và latency trung bình cao hơn Single ở cả ba LB. Phiên đo khác ngày, tải nền, đường mạng, cách ghi log và cách tính cửa sổ có khác biệt. Không tách riêng được tác động của số nguồn tải. Không so trực tiếp tài nguyên, đồng bộ hay phân vị gộp giữa hai mô hình.

### Phân vị và tài nguyên

Ví dụ ở 200 VUs. Đơn vị ms. Từng phân vị là trung bình ± SD của ba lần lặp riêng theo client. Single chỉ lưu đến P95, không suy diễn P99 và P99.9.

| LB | Client Multi | P95 | P99 | P99.9 |
| --- | --- | --- | --- | --- |
| nginx | windows | 58,39 ± 3,77 | 181,33 ± 137,73 | 3.428,22 ± 186,88 |
| nginx | ubuntu | 59,75 ± 3,81 | 297,34 ± 327,19 | 3.432,37 ± 153,67 |
| haproxy | windows | 106,50 ± 16,20 | 177,43 ± 22,41 | 1.684,41 ± 228,29 |
| haproxy | ubuntu | 108,52 ± 16,44 | 179,24 ± 21,22 | 1.729,48 ± 443,61 |
| envoy | windows | 101,89 ± 3,85 | 151,12 ± 0,91 | 240,94 ± 53,17 |
| envoy | ubuntu | 122,64 ± 9,82 | 157,09 ± 1,76 | 232,69 ± 14,48 |

| Tổng VUs | CPU Windows TB/đỉnh % | CPU VM TB/đỉnh % | RAM trống min Win/VM MiB | Lệch max ms | Chồng lấp min % |
| --- | --- | --- | --- | --- | --- |
| 10 | 73,68/87,12 | 34,95/38,82 | 3.712/1.109 | 28,414 | 99,813 |
| 50 | 85,56/96,72 | 42,98/46,46 | 2.335/1.097 | 26,205 | 99,868 |
| 100 | 83,03/92,04 | 43,91/48,17 | 3.177/1.078 | 29,561 | 99,881 |
| 200 | 84,45/97,54 | 44,08/48,99 | 2.294/1.063 | 29,218 | 99,902 |

CPU là trung bình của các trung bình lượt và đỉnh quan sát trong khoảng giao. RAM còn trống lấy min từ mẫu hệ thống và worker. Swap VM trong mẫu Multi bằng 0. Bốn cảnh báo chính do CPU Windows đạt ít nhất 95%. Độ lệch scenario dưới 100 ms và tỷ lệ giao trên hợp vượt 95% ở cả 36 lượt. Từ B sang C, RPS giảm từ 4.592,65 xuống 4.441,10 và latency tăng từ 21,571 lên 44,765 ms. Các mẫu cho thấy giới hạn thông lượng trên máy dùng chung, chưa xác định thành phần gây nghẽn.

## 15. Phân tích HTTP 503 của Envoy

- Single ngày 20/12 ghi nhận hai check khác HTTP 200 ở Envoy 200 VUs. Dữ liệu tổng hợp của hai lượt này không xác định mã phản hồi. Không gán mã 503 từ thử nghiệm khác.
- Phiên chẩn đoán độc lập ngày 20/12 ở 200 VUs, RUN-ID 20261220T082153Z-f1e7439aacd84caa9e333cbd7cff118c, ghi nhận 5, 0, 5 lỗi qua ba lượt. Mười dòng access log trong các tệp envoy.jsonl đều có HTTP 503, cờ UC và upstream_reset_before_response_started{connection_termination}. Các dòng này nằm trong kho minh chứng riêng. Không cộng chúng vào Single hay Multi.
- Multi ngày 23/12 có 14 phản hồi 503, tất cả ở Envoy. A có 2 tại 50 VUs, B có 4 tại 100 VUs, C có 8 tại 200 VUs. Cả 14 nội dung phản hồi báo kết nối upstream kết thúc trước khi có header. Dấu hiệu phù hợp với cơ chế quan sát ở phiên chẩn đoán. Không ghép các request giữa hai phiên.
- Chưa xác định bên đóng kết nối đầu tiên hoặc nguyên nhân gốc. Không suy ra lỗi cấu hình Envoy, timeout keep-alive, lỗi backend hay thiếu CPU từ các số đếm này. Để phân biệt, cần đồng bộ log hai đầu theo request ID, quan sát vòng đời kết nối và thử thay đổi từng yếu tố trong một phiên riêng.

## 16. Toàn vẹn dữ liệu WRR 3:1

Ubuntu dùng 10 worker ghi 1.000 ID cho mỗi LB qua POST /api/wrr, đọc lại qua GET /api/wrr, sau đó đọc từng ID trực tiếp qua cả hai backend. Tổng 3.000 POST trả 201, 9.000 GET trả 200. Tham số integrity kích hoạt xử lý riêng sau khi LB chuyển tiếp tới /api. Redis dùng HSETNX theo namespace RUN-ID và LB. Bản ghi gồm ID, nội dung UTF-8, SHA-256 và backend ghi. Client kiểm tra backend đọc, so sánh nguyên payload với mẫu xác định trước và tự tính lại SHA-256. Tập ID và nội dung được đối chiếu thêm với Redis.

| LB | Ghi B1/B2 | Đọc qua LB B1/B2 | Đọc khác bên ghi qua LB | Đúng trực tiếp B1/B2 | Số ID |
| --- | --- | --- | --- | --- | --- |
| nginx | 750/250 | 750/250 | 302 | 1000/1000 | 1000 |
| haproxy | 751/249 | 750/250 | 359 | 1000/1000 | 1000 |
| envoy | 750/250 | 749/251 | 377 | 1000/1000 | 1000 |

Phân phối sai lệch tối đa 0,1 điểm phần trăm so với 75/25. Với số yêu cầu hữu hạn và nhiều kết nối đồng thời, biên đo có thể cắt ngang chu kỳ lập lịch. Chưa truy vết bộ lập lịch để khẳng định lý do cụ thể. WRR chọn backend cho từng request. Mỗi bên nhận trọn payload. Có 1.038/3.000 lần đọc qua LB do backend khác bên ghi phục vụ. Kiểm tra trực tiếp xác nhận đủ 3.000 trường hợp đọc chéo. Tỷ lệ toàn vẹn 100%, không thiếu, trùng, sai ID, sai payload, sai checksum hay lỗi HTTP trong 12.000 request.

| Đối chứng trước thử nghiệm | Ghi B1 | Đọc B1 | Đọc B2 |
|---|---:|---:|---:|
| Bộ nhớ riêng | 201 | 200 | 404 |
| Redis chung | 201 | 200 | 200 |

Đối chứng trên cả ba LB dùng namespace riêng. HTTP 409 khi ghi trùng và 404 khi đọc ID chưa có là kết quả kiểm thử dự kiến. Redis chung giải quyết đọc sau ghi giữa hai backend trong phạm vi đã thử. Redis đơn lẻ chưa có HA. AOF và volume chưa bảo đảm bền vững trong mọi sự cố, chưa kiểm tra ghi đồng thời trên cùng ID hoặc mất điện.

## 17. Dashboard và nguồn minh chứng

Trang Kết quả đọc GET /api/archive từ các tệp lưu, tách khỏi Demo và điều khiển k6. Kiểm tra ngày 23/12 đạt 66/66 test Dashboard. Edge đã kiểm tra tám tổ hợp Single/Multi, ba LB, tab WRR, bộ lọc, tiếng Việt, giao diện sáng/tối và chiều rộng 1280, 1366, 1536 px. Không có script build Dashboard. Hậu kiểm triển khai WRR ghi nhận REST, HTTP/2 ALPN h2, gRPC thành công trên ba LB gốc. Kiểm tra hoạt động các tuyến RR, WRR, least và IP hash không đo lại thời gian failover hay hiệu quả least khi tải lệch.

| Phiên | RUN-ID | Lượt chính | JSON k6 đối chiếu |
| --- | --- | --- | --- |
| S | 20261220T073342Z-be5f02bb383245d38a4316fa5cb5f4c1 | 36 | 36 |
| A | 20261223T083705Z-18288d13a24a4d7c80add1b2ef30d499 | 18 | 72 |
| B | 20261223T085747Z-3ad4659e63d646cca72c3e78971c4d63 | 9 | 36 |
| C | 20261223T090952Z-589e9e8e6b2142649dd623f332e5eeb6 | 9 | 36 |
| WRR | 20261223T101705Z-39250d5252a545aebd382e4b0be3ef52 | 12.000 request | Python HTTP |

- [Ma trận đã xác minh](benchmark/results/multi-client/tong-hop-20261223T090952Z-589e9e8e6b2142649dd623f332e5eeb6/TONG_HOP.md) gồm các bảng comparison, summary, clients, resources, totals, http_errors và dữ liệu từng lượt single_runs, multi_runs. Thư mục gốc của Single là benchmark/results/rest-matrix, của Multi là benchmark/results/multi-client. Tra theo RUN-ID cùng id từng lượt.
- [Thực nghiệm WRR](benchmark/WRR_DATA_INTEGRITY.md) và [bảng WRR](benchmark/results/wrr-integrity/20261223T101705Z-39250d5252a545aebd382e4b0be3ef52/comparison.csv). Nguồn đối chứng là test.jsonl. Bản sao công khai chỉ dùng bảng tổng hợp và đối chứng. Phục hồi dữ liệu thô từ kho riêng khi cần chạy kiểm toán sâu.
- [Demo WRR trên Dashboard](docs/dashboard-23-12/11-wrr-demo-vi.png) minh họa hai backend cùng truy cập Redis. Mũi tên hai chiều mô tả kiến trúc. Bộ đếm 15/5 lấy từ 20 phản hồi HTTP. Khối toàn vẹn đọc dữ liệu đã lưu qua `/api/archive`, độc lập với bộ đếm trực tiếp. Ảnh không xác nhận trạng thái Redis hoặc phiên đăng nhập.
- [Danh mục 12 ảnh và bảng cho Word](docs/dashboard-23-12/README.md). Ưu tiên [Single](docs/dashboard-23-12/06-single.png), [Multi](docs/dashboard-23-12/02-multi-light.png), [phân vị](docs/dashboard-23-12/03-percentiles.png), [sơ đồ](docs/dashboard-23-12/10-flow.png), [WRR](docs/dashboard-23-12/07-wrr.png), [đối chứng](docs/dashboard-23-12/09-control.png).
- [Lệnh cài đặt](README.md) và [chẩn đoán Envoy](benchmark/ENVOY_DIAGNOSTIC.md). Tệp metadata, log gốc, ảnh chụp Redis và RUN cũ tháng 11 được lưu riêng để đối chiếu.

## 18. Kết luận và hướng phát triển

Ở Multi, HAProxy có RPS trung bình cao nhất tại 10 VUs, Nginx dẫn đầu tại 50, 100 và 200 VUs. Ở 200 VUs, Nginx đồng thời có P99.9 lớn trên cả hai client, còn Envoy có 503 ở cả ba lần lặp. Cần cân nhắc đồng thời thông lượng, độ trễ đuôi và lỗi. Chỉ ba lần lặp trong một lab dùng chung tài nguyên chưa đủ để xếp hạng phổ quát. Phân phối gần 3:1 và toàn vẹn 100% trả lời hai câu hỏi khác nhau. Đối chứng xác nhận vai trò của kho dữ liệu chung.

Ưu tiên tiếp theo là tách máy phát tải khỏi máy phục vụ, cố định phiên bản image theo digest, tăng số lần lặp, đo hội tụ failover, truy vết lỗi upstream và kiểm thử phục hồi Redis. Các mục này là đề xuất, chưa được tính vào kết quả.
