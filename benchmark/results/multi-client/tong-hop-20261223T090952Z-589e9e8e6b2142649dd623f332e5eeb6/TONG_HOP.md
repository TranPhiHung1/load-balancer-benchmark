# REST GET /api · Ma trận Multi-Client ngày 23/12/2026

## Kết quả chính

ABC là tổng ba giai đoạn. S là Single-Client ngày 20/12/2026, được thống kê riêng. Cột trạng thái theo thứ tự OK, WARN, FAILED. Không tính warm-up vào lượt đo.

| Phiên | Lượt | Trạng thái | Request | HTTP 200 | Khác 200 | Lỗi % | RPS cả phiên | Avg ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S | 36 | 34/0/2 | 5098785 | 5098783 | 2 | 0.0000392 | 4717.24 | 18.88 |
| ABC | 36 | 26/4/6 | 4750580 | 4750566 | 14 | 0.0002947 | 4393.80 | 20.29 |
| A | 18 | 15/2/1 | 2307523 | 2307521 | 2 | 0.0000867 | 4270.64 | 6.85 |
| B | 9 | 7/0/2 | 1241347 | 1241343 | 4 | 0.0003222 | 4592.65 | 21.57 |
| C | 9 | 4/2/3 | 1201710 | 1201702 | 8 | 0.0006657 | 4441.10 | 44.77 |


RPS cả phiên dùng tổng request chia tổng thời gian đo, bỏ thời gian nghỉ. Avg cả phiên có trọng số theo số request. Các bảng ± dùng trung bình và độ lệch chuẩn mẫu qua 3 lần lặp, giữ WARN và FAILED. Tỷ lệ lỗi theo tổng request của nhóm. Trong CSV và JSON, error_rate và overlap_ratio là tỷ lệ 0–1, hậu tố pct là phần trăm.

## Multi-Client theo mức tải

| VUs | LB | Trạng thái | N | HTTP 200 | Lỗi | Lỗi % | RPS | Avg ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 10 | nginx | 3/0/0 | 387972 | 387972 | 0 | 0.000000 | 4307.98 ± 615.37 | 2.193 ± 0.289 |
| 10 | haproxy | 3/0/0 | 400852 | 400852 | 0 | 0.000000 | 4452.58 ± 663.03 | 2.137 ± 0.350 |
| 10 | envoy | 3/0/0 | 358919 | 358919 | 0 | 0.000000 | 3985.60 ± 553.04 | 2.384 ± 0.311 |
| 50 | nginx | 2/1/0 | 417249 | 417249 | 0 | 0.000000 | 4633.25 ± 559.58 | 10.704 ± 1.339 |
| 50 | haproxy | 2/1/0 | 343218 | 343218 | 0 | 0.000000 | 3811.31 ± 268.28 | 12.947 ± 0.933 |
| 50 | envoy | 2/0/1 | 399313 | 399311 | 2 | 0.000501 | 4433.30 ± 392.44 | 11.144 ± 1.042 |
| 100 | nginx | 3/0/0 | 455797 | 455797 | 0 | 0.000000 | 5059.44 ± 35.88 | 19.575 ± 0.139 |
| 100 | haproxy | 3/0/0 | 387205 | 387205 | 0 | 0.000000 | 4297.24 ± 61.87 | 23.062 ± 0.333 |
| 100 | envoy | 1/0/2 | 398345 | 398341 | 4 | 0.001004 | 4421.39 ± 172.42 | 22.432 ± 0.878 |
| 200 | nginx | 2/1/0 | 442919 | 442919 | 0 | 0.000000 | 4909.37 ± 177.60 | 40.512 ± 1.495 |
| 200 | haproxy | 2/1/0 | 354305 | 354305 | 0 | 0.000000 | 3928.38 ± 507.13 | 51.237 ± 7.134 |
| 200 | envoy | 0/0/3 | 404486 | 404478 | 8 | 0.001978 | 4485.46 ± 18.58 | 44.331 ± 0.182 |


## Từng client · latency tính bằng ms

VUs là tổng của hai client chia đều. Các phân vị được tính riêng trên từng client. SD thể hiện biến động giữa các lượt.

| VUs | LB | Client | N | RPS | Avg | P95 | P99 | P99.9 | Lỗi % |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 10 | nginx | windows | 217030 | 2411.31 ± 420.93 | 1.97 ± 0.31 | 3.16 ± 0.46 | 5.21 ± 0.85 | 8.57 ± 1.46 | 0.000000 |
| 10 | nginx | ubuntu | 170942 | 1899.21 ± 194.52 | 2.48 ± 0.24 | 3.88 ± 0.14 | 5.94 ± 0.65 | 9.87 ± 1.45 | 0.000000 |
| 10 | haproxy | windows | 226371 | 2515.11 ± 432.48 | 1.90 ± 0.37 | 3.07 ± 0.65 | 4.88 ± 0.94 | 7.41 ± 1.73 | 0.000000 |
| 10 | haproxy | ubuntu | 174481 | 1938.52 ± 231.24 | 2.45 ± 0.31 | 3.92 ± 0.30 | 5.62 ± 0.80 | 8.51 ± 1.60 | 0.000000 |
| 10 | envoy | windows | 196661 | 2185.02 ± 348.14 | 2.18 ± 0.33 | 3.37 ± 0.50 | 5.03 ± 0.69 | 7.28 ± 1.09 | 0.000000 |
| 10 | envoy | ubuntu | 162258 | 1802.65 ± 203.52 | 2.64 ± 0.28 | 3.95 ± 0.19 | 5.63 ± 0.56 | 8.08 ± 0.71 | 0.000000 |
| 50 | nginx | windows | 217089 | 2411.47 ± 296.41 | 10.29 ± 1.31 | 20.90 ± 2.59 | 31.66 ± 5.50 | 95.75 ± 13.24 | 0.000000 |
| 50 | nginx | ubuntu | 200160 | 2222.82 ± 263.46 | 11.15 ± 1.37 | 22.23 ± 2.84 | 33.48 ± 6.25 | 102.39 ± 12.80 | 0.000000 |
| 50 | haproxy | windows | 176418 | 1959.41 ± 141.02 | 12.60 ± 0.93 | 30.07 ± 2.90 | 39.89 ± 3.52 | 63.21 ± 3.77 | 0.000000 |
| 50 | haproxy | ubuntu | 166800 | 1852.32 ± 127.71 | 13.31 ± 0.93 | 31.57 ± 2.74 | 41.42 ± 3.76 | 62.89 ± 5.90 | 0.000000 |
| 50 | envoy | windows | 208466 | 2315.76 ± 231.61 | 10.69 ± 1.14 | 23.97 ± 2.20 | 30.40 ± 4.16 | 43.32 ± 8.28 | 0.000480 |
| 50 | envoy | ubuntu | 190847 | 2119.40 ± 162.00 | 11.64 ± 0.93 | 25.48 ± 1.67 | 32.02 ± 3.88 | 45.45 ± 10.23 | 0.000524 |
| 100 | nginx | windows | 233019 | 2587.53 ± 13.06 | 19.15 ± 0.10 | 38.97 ± 0.85 | 63.12 ± 0.40 | 446.02 ± 46.34 | 0.000000 |
| 100 | nginx | ubuntu | 222778 | 2472.89 ± 22.81 | 20.02 ± 0.18 | 40.07 ± 1.09 | 65.32 ± 0.48 | 472.64 ± 36.77 | 0.000000 |
| 100 | haproxy | windows | 195351 | 2168.94 ± 18.83 | 22.86 ± 0.20 | 60.37 ± 2.69 | 79.03 ± 2.99 | 455.42 ± 101.34 | 0.000000 |
| 100 | haproxy | ubuntu | 191854 | 2129.34 ± 42.81 | 23.27 ± 0.47 | 62.40 ± 2.87 | 80.15 ± 3.27 | 432.31 ± 22.28 | 0.000000 |
| 100 | envoy | windows | 205527 | 2282.39 ± 110.75 | 21.75 ± 1.07 | 55.86 ± 1.14 | 71.69 ± 3.20 | 100.27 ± 5.29 | 0.001460 |
| 100 | envoy | ubuntu | 192818 | 2140.31 ± 61.97 | 23.16 ± 0.67 | 60.87 ± 0.37 | 75.15 ± 2.39 | 110.87 ± 9.32 | 0.000519 |
| 200 | nginx | windows | 229003 | 2539.61 ± 75.12 | 39.18 ± 1.16 | 58.39 ± 3.77 | 181.33 ± 137.73 | 3428.22 ± 186.88 | 0.000000 |
| 200 | nginx | ubuntu | 213916 | 2371.10 ± 111.82 | 41.95 ± 2.04 | 59.75 ± 3.81 | 297.34 ± 327.19 | 3432.37 ± 153.67 | 0.000000 |
| 200 | haproxy | windows | 177650 | 1970.80 ± 250.84 | 51.09 ± 7.00 | 106.50 ± 16.20 | 177.43 ± 22.41 | 1684.41 ± 228.29 | 0.000000 |
| 200 | haproxy | ubuntu | 176655 | 1958.68 ± 258.03 | 51.39 ± 7.28 | 108.52 ± 16.44 | 179.24 ± 21.22 | 1729.48 ± 443.61 | 0.000000 |
| 200 | envoy | windows | 205718 | 2282.67 ± 31.81 | 43.61 ± 0.61 | 101.89 ± 3.85 | 151.12 ± 0.91 | 240.94 ± 53.17 | 0.000972 |
| 200 | envoy | ubuntu | 198768 | 2204.24 ± 13.33 | 45.09 ± 0.28 | 122.64 ± 9.82 | 157.09 ± 1.76 | 232.69 ± 14.48 | 0.003019 |


## Đồng bộ

| VUs | LB | Lệch scenario ms | Max ms | FIRST max ms | Giao trên hợp % | Min % | Swap max MiB | Load1 max |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 10 | nginx | 18.18 ± 9.51 | 28.41 | 27.41 | 99.881 ± 0.063 | 99.813 | 0.0 | 1.60 |
| 10 | haproxy | 7.11 ± 5.93 | 13.96 | 14.96 | 99.956 ± 0.038 | 99.912 | 0.0 | 1.40 |
| 10 | envoy | 16.15 ± 13.47 | 25.53 | 25.53 | 99.889 ± 0.082 | 99.832 | 0.0 | 1.27 |
| 50 | nginx | 9.91 ± 6.10 | 16.37 | 15.37 | 99.957 ± 0.032 | 99.92 | 0.0 | 1.81 |
| 50 | haproxy | 5.27 ± 2.97 | 7.54 | 9.36 | 99.979 ± 0.012 | 99.967 | 0.0 | 1.80 |
| 50 | envoy | 16.97 ± 9.60 | 26.20 | 27.20 | 99.917 ± 0.053 | 99.868 | 0.0 | 1.93 |
| 100 | nginx | 9.98 ± 5.70 | 15.85 | 12.85 | 99.962 ± 0.022 | 99.938 | 0.0 | 1.72 |
| 100 | haproxy | 12.70 ± 3.23 | 16.16 | 14.16 | 99.952 ± 0.013 | 99.937 | 0.0 | 2.02 |
| 100 | envoy | 15.63 ± 13.17 | 29.56 | 28.56 | 99.940 ± 0.054 | 99.881 | 0.0 | 1.87 |
| 200 | nginx | 14.65 ± 6.08 | 20.20 | 22.20 | 99.947 ± 0.017 | 99.929 | 0.0 | 1.89 |
| 200 | haproxy | 15.41 ± 13.10 | 29.22 | 23.22 | 99.947 ± 0.041 | 99.902 | 0.0 | 1.92 |
| 200 | envoy | 18.46 ± 5.82 | 25.19 | 25.19 | 99.936 ± 0.020 | 99.913 | 0.0 | 1.79 |


## Đối chiếu Single và Multi cùng tổng VUs

Single chạy trên Ubuntu VMware ngày 20/12. Multi ngày 23/12 chia tải giữa Windows và Ubuntu VMware. Cả hai dùng GET /api, constant-vus, đo 30 giây, nhưng đường mạng và tải nền có thể khác. Windows, VM và Docker dùng chung laptop. Không thể tách riêng tác động của số client hay kết luận giới hạn riêng của LB.

RPS Single lấy từ k6. RPS Multi dùng tổng N chia khoảng từ lúc bắt đầu sớm nhất đến kết thúc muộn nhất, ước tính từ scenario và count/rate. Chênh lệch RPS chỉ mô tả thông lượng quan sát theo hai cách đo gần tương ứng. Avg là http_req_duration. Δ = (Multi / Single − 1) × 100 theo trung bình 3 lượt. Không đối chiếu phân vị gộp, tài nguyên hay đồng bộ giữa hai mô hình. Ghi log lỗi và thời điểm lấy mẫu cũng khác nhau.

| VUs | LB | S RPS | M RPS | Δ % | S Avg ms | M Avg ms | Δ % | S lỗi % | M lỗi % |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 10 | nginx | 4002.02 ± 335.75 | 4307.98 ± 615.37 | 7.65 | 2.39 ± 0.21 | 2.19 ± 0.29 | -8.35 | 0.000000 | 0.000000 |
| 10 | haproxy | 3826.52 ± 316.45 | 4452.58 ± 663.03 | 16.36 | 2.50 ± 0.21 | 2.14 ± 0.35 | -14.45 | 0.000000 | 0.000000 |
| 10 | envoy | 3648.65 ± 247.68 | 3985.60 ± 553.04 | 9.23 | 2.63 ± 0.18 | 2.38 ± 0.31 | -9.41 | 0.000000 | 0.000000 |
| 50 | nginx | 5508.11 ± 223.66 | 4633.25 ± 559.58 | -15.88 | 8.90 ± 0.37 | 10.70 ± 1.34 | 20.29 | 0.000000 | 0.000000 |
| 50 | haproxy | 4924.80 ± 342.67 | 3811.31 ± 268.28 | -22.61 | 10.00 ± 0.66 | 12.95 ± 0.93 | 29.44 | 0.000000 | 0.000000 |
| 50 | envoy | 4880.21 ± 213.90 | 4433.30 ± 392.44 | -9.16 | 10.07 ± 0.45 | 11.14 ± 1.04 | 10.70 | 0.000000 | 0.000501 |
| 100 | nginx | 5515.67 ± 269.48 | 5059.44 ± 35.88 | -8.27 | 17.95 ± 0.90 | 19.57 ± 0.14 | 9.06 | 0.000000 | 0.000000 |
| 100 | haproxy | 4744.22 ± 25.10 | 4297.24 ± 61.87 | -9.42 | 20.87 ± 0.11 | 23.06 ± 0.33 | 10.51 | 0.000000 | 0.000000 |
| 100 | envoy | 4911.25 ± 175.16 | 4421.39 ± 172.42 | -9.97 | 20.17 ± 0.71 | 22.43 ± 0.88 | 11.22 | 0.000000 | 0.001004 |
| 200 | nginx | 5194.49 ± 434.32 | 4909.37 ± 177.60 | -5.49 | 38.38 ± 3.13 | 40.51 ± 1.50 | 5.55 | 0.000000 | 0.000000 |
| 200 | haproxy | 4615.23 ± 78.52 | 3928.38 ± 507.13 | -14.88 | 43.06 ± 0.74 | 51.24 ± 7.13 | 18.98 | 0.000000 | 0.000000 |
| 200 | envoy | 4833.64 ± 233.69 | 4485.46 ± 18.58 | -7.20 | 41.15 ± 2.04 | 44.33 ± 0.18 | 7.74 | 0.000459 | 0.001978 |


## Kiểm tra tính đầy đủ và sai lệch

Mỗi bộ có 36 khóa duy nhất (LB, VUs, lần lặp), đủ 3 LB × 4 tải × 3 vòng. Đã đối chiếu 144 JSON k6 Multi gồm cả warm-up và 36 JSON k6 Single với các lượt tương ứng. Tính lại n, trung bình và SD của các nhóm gốc. Cả 576 dòng Single đều khớp với n = 3, bao gồm lượt 032 và 034 FAILED trong nhóm Envoy 200 VUs. Dữ liệu Single chỉ xác nhận khác HTTP 200 qua check, không suy đoán mã lỗi.

| Phiên | RUN-ID | Trạng thái | Số JSON k6 | Dòng nhóm |
| --- | --- | --- | --- | --- |
| S | 20261220T073342Z-be5f02bb383245d38a4316fa5cb5f4c1 | REVIEW | 36 | 576 |
| A | 20261223T083705Z-18288d13a24a4d7c80add1b2ef30d499 | REVIEW | 72 | 690 |
| B | 20261223T085747Z-3ad4659e63d646cca72c3e78971c4d63 | REVIEW | 36 | 345 |
| C | 20261223T090952Z-589e9e8e6b2142649dd623f332e5eeb6 | REVIEW | 36 | 345 |


## Các lượt cần lưu ý

| Phiên | Lượt | Trạng thái | Khác 200 | Ghi chú |
| --- | --- | --- | --- | --- |
| S | 032-envoy-200vu-r2 | FAILED | 1 | HTTP errors |
| S | 034-envoy-200vu-r3 | FAILED | 1 | HTTP errors |
| A | 010-haproxy-50vu-r1 | WARN | 0 | windows CPU >=95% |
| A | 014-nginx-50vu-r2 | WARN | 0 | windows CPU >=95% |
| A | 018-envoy-50vu-r3 | FAILED | 2 | windows HTTP errors / ubuntu HTTP errors |
| B | 006-envoy-100vu-r2 | FAILED | 2 | windows HTTP errors |
| B | 008-envoy-100vu-r3 | FAILED | 2 | windows HTTP errors / ubuntu HTTP errors |
| C | 001-nginx-200vu-r1 | WARN | 0 | windows CPU >=95% |
| C | 003-envoy-200vu-r1 | FAILED | 2 | ubuntu HTTP errors |
| C | 005-envoy-200vu-r2 | FAILED | 4 | windows HTTP errors / ubuntu HTTP errors |
| C | 007-envoy-200vu-r3 | FAILED | 2 | windows HTTP errors / ubuntu HTTP errors |
| C | 009-haproxy-200vu-r3 | WARN | 0 | windows CPU >=95% |
| A | warm-015-haproxy-50vu-r2 | WARN | 0 | windows CPU >=95% |


## CPU và RAM trong khoảng giao

CPU host theo toàn hệ thống. Với k6 và Docker, 100% tương ứng một CPU logic. RAM tính bằng MiB. Min khả dụng lấy từ cả mẫu worker và hệ thống. Đỉnh chỉ đại diện cho mẫu quan sát. Bảng liệt kê LB đang đo, resources.csv và resources.json có cả các LB còn lại.

| VUs | LB | Thành phần | CPU % | Đỉnh % | RAM TB | RAM đỉnh | Khả dụng min |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 10 | nginx | windows | 74.16 ± 1.36 | 83.42 | 18665.79 ± 83.59 | 18810.44 | 5468.23 |
| 10 | nginx | ubuntu | 35.73 ± 1.80 | 38.30 | 474.98 ± 4.60 | 485.18 | 1109.16 |
| 10 | nginx | windows_k6 | 104.44 ± 1.35 | 150.98 | 39.80 ± 0.96 | 47.27 | — |
| 10 | nginx | ubuntu_k6 | 127.87 ± 7.29 | 135.91 | 46.55 ± 0.66 | 52.45 | — |
| 10 | nginx | nginx-lb | 61.34 ± 1.24 | 64.88 | 8.39 ± 0.28 | 8.95 | — |
| 10 | nginx | backend-1 | 85.77 ± 1.35 | 91.39 | 73.33 ± 9.64 | 84.77 | — |
| 10 | nginx | backend-2 | 86.65 ± 1.65 | 92.09 | 77.38 ± 8.71 | 89.87 | — |
| 10 | haproxy | windows | 76.06 ± 4.99 | 87.12 | 19120.48 ± 1068.10 | 20570.43 | 3711.95 |
| 10 | haproxy | ubuntu | 35.42 ± 1.66 | 38.82 | 472.85 ± 1.58 | 482.59 | 1111.75 |
| 10 | haproxy | windows_k6 | 102.31 ± 10.81 | 143.38 | 39.91 ± 1.25 | 47.46 | — |
| 10 | haproxy | ubuntu_k6 | 125.53 ± 6.55 | 136.88 | 47.16 ± 0.80 | 52.78 | — |
| 10 | haproxy | haproxy-lb | 110.88 ± 3.00 | 117.54 | 100.06 ± 0.41 | 100.90 | — |
| 10 | haproxy | backend-1 | 90.26 ± 2.47 | 99.57 | 81.45 ± 8.90 | 90.94 | — |
| 10 | haproxy | backend-2 | 91.68 ± 1.73 | 95.83 | 63.82 ± 0.21 | 65.28 | — |
| 10 | envoy | windows | 70.81 ± 3.31 | 78.21 | 18628.83 ± 121.77 | 18751.54 | 5518.25 |
| 10 | envoy | ubuntu | 33.71 ± 1.32 | 36.43 | 474.69 ± 1.89 | 483.00 | 1111.34 |
| 10 | envoy | windows_k6 | 100.01 ± 3.44 | 141.63 | 39.09 ± 1.11 | 47.46 | — |
| 10 | envoy | ubuntu_k6 | 119.83 ± 5.18 | 126.90 | 46.26 ± 0.55 | 51.66 | — |
| 10 | envoy | envoy-lb | 152.78 ± 3.26 | 160.85 | 69.39 ± 0.59 | 70.11 | — |
| 10 | envoy | backend-1 | 79.91 ± 0.31 | 85.68 | 64.97 ± 3.63 | 69.89 | — |
| 10 | envoy | backend-2 | 79.94 ± 1.42 | 85.29 | 72.70 ± 8.49 | 87.70 | — |
| 50 | nginx | windows | 85.84 ± 5.31 | 96.72 | 19772.90 ± 882.63 | 20756.35 | 3504.23 |
| 50 | nginx | ubuntu | 43.49 ± 2.44 | 46.46 | 484.45 ± 0.39 | 497.07 | 1097.27 |
| 50 | nginx | windows_k6 | 114.21 ± 17.70 | 153.62 | 46.94 ± 0.62 | 56.01 | — |
| 50 | nginx | ubuntu_k6 | 158.86 ± 8.80 | 169.73 | 53.62 ± 0.99 | 62.11 | — |
| 50 | nginx | nginx-lb | 73.81 ± 2.70 | 78.85 | 8.76 ± 0.07 | 9.53 | — |
| 50 | nginx | backend-1 | 103.93 ± 2.28 | 114.95 | 83.51 ± 14.39 | 96.87 | — |
| 50 | nginx | backend-2 | 104.88 ± 0.78 | 109.41 | 94.84 ± 1.51 | 96.84 | — |
| 50 | haproxy | windows | 88.01 ± 2.53 | 96.55 | 20201.86 ± 1048.04 | 21091.00 | 3177.56 |
| 50 | haproxy | ubuntu | 42.46 ± 1.47 | 45.77 | 479.82 ± 3.23 | 490.77 | 1103.57 |
| 50 | haproxy | windows_k6 | 99.62 ± 11.87 | 148.93 | 45.19 ± 0.60 | 52.38 | — |
| 50 | haproxy | ubuntu_k6 | 154.42 ± 5.72 | 164.58 | 52.52 ± 0.22 | 59.40 | — |
| 50 | haproxy | haproxy-lb | 121.00 ± 2.48 | 148.91 | 101.46 ± 0.10 | 102.20 | — |
| 50 | haproxy | backend-1 | 102.33 ± 2.25 | 108.58 | 86.46 ± 13.41 | 97.36 | — |
| 50 | haproxy | backend-2 | 103.66 ± 1.66 | 108.71 | 80.86 ± 12.05 | 95.78 | — |
| 50 | envoy | windows | 82.82 ± 4.40 | 93.28 | 19643.75 ± 1085.40 | 21940.73 | 2335.35 |
| 50 | envoy | ubuntu | 42.98 ± 0.28 | 45.43 | 483.00 ± 1.11 | 494.04 | 1100.30 |
| 50 | envoy | windows_k6 | 113.31 ± 7.59 | 159.42 | 46.70 ± 0.65 | 56.08 | — |
| 50 | envoy | ubuntu_k6 | 156.37 ± 1.28 | 162.66 | 53.61 ± 0.33 | 60.12 | — |
| 50 | envoy | envoy-lb | 198.72 ± 7.94 | 210.50 | 74.33 ± 0.94 | 75.14 | — |
| 50 | envoy | backend-1 | 102.51 ± 0.91 | 107.10 | 81.54 ± 13.41 | 97.33 | — |
| 50 | envoy | backend-2 | 103.08 ± 0.73 | 106.28 | 87.69 ± 14.64 | 97.12 | — |
| 100 | nginx | windows | 82.09 ± 0.38 | 89.42 | 20873.10 ± 93.17 | 21047.27 | 3220.49 |
| 100 | nginx | ubuntu | 44.96 ± 0.13 | 48.17 | 499.68 ± 3.84 | 516.17 | 1078.17 |
| 100 | nginx | windows_k6 | 120.42 ± 3.11 | 167.46 | 55.70 ± 0.30 | 64.59 | — |
| 100 | nginx | ubuntu_k6 | 163.79 ± 0.36 | 175.54 | 61.36 ± 0.25 | 71.03 | — |
| 100 | nginx | nginx-lb | 74.75 ± 0.55 | 79.21 | 9.81 ± 0.18 | 10.79 | — |
| 100 | nginx | backend-1 | 105.13 ± 0.23 | 108.43 | 72.44 ± 0.41 | 74.11 | — |
| 100 | nginx | backend-2 | 106.89 ± 0.41 | 108.96 | 74.46 ± 0.36 | 75.48 | — |
| 100 | haproxy | windows | 83.93 ± 0.82 | 92.04 | 20863.30 ± 52.10 | 20960.28 | 3299.42 |
| 100 | haproxy | ubuntu | 43.53 ± 0.24 | 45.71 | 493.42 ± 6.41 | 508.34 | 1086.00 |
| 100 | haproxy | windows_k6 | 110.51 ± 6.77 | 139.48 | 53.82 ± 0.22 | 60.21 | — |
| 100 | haproxy | ubuntu_k6 | 157.12 ± 0.91 | 163.67 | 60.72 ± 0.32 | 67.16 | — |
| 100 | haproxy | haproxy-lb | 124.80 ± 0.63 | 132.88 | 102.35 ± 0.07 | 103.40 | — |
| 100 | haproxy | backend-1 | 103.92 ± 1.14 | 107.74 | 72.68 ± 0.13 | 73.55 | — |
| 100 | haproxy | backend-2 | 105.79 ± 0.42 | 111.37 | 74.35 ± 0.04 | 74.92 | — |
| 100 | envoy | windows | 83.09 ± 0.85 | 89.43 | 20906.03 ± 39.28 | 21106.60 | 3177.27 |
| 100 | envoy | ubuntu | 43.25 ± 0.53 | 45.12 | 493.61 ± 3.81 | 506.65 | 1087.69 |
| 100 | envoy | windows_k6 | 117.18 ± 6.57 | 159.35 | 54.65 ± 0.44 | 63.34 | — |
| 100 | envoy | ubuntu_k6 | 156.35 ± 1.94 | 164.56 | 60.25 ± 0.20 | 66.14 | — |
| 100 | envoy | envoy-lb | 202.12 ± 3.57 | 221.29 | 79.01 ± 0.43 | 80.31 | — |
| 100 | envoy | backend-1 | 103.09 ± 0.60 | 108.55 | 72.61 ± 0.59 | 73.62 | — |
| 100 | envoy | backend-2 | 104.76 ± 0.60 | 113.43 | 74.00 ± 1.32 | 75.49 | — |
| 200 | nginx | windows | 83.47 ± 2.05 | 97.54 | 21147.93 ± 97.06 | 21401.36 | 2854.36 |
| 200 | nginx | ubuntu | 44.79 ± 0.85 | 48.99 | 517.65 ± 4.16 | 531.01 | 1063.33 |
| 200 | nginx | windows_k6 | 120.37 ± 6.71 | 168.17 | 70.39 ± 0.15 | 79.86 | — |
| 200 | nginx | ubuntu_k6 | 162.16 ± 2.60 | 177.71 | 74.70 ± 0.61 | 84.46 | — |
| 200 | nginx | nginx-lb | 74.45 ± 1.04 | 82.92 | 11.67 ± 0.17 | 12.52 | — |
| 200 | nginx | backend-1 | 104.67 ± 0.15 | 108.58 | 73.90 ± 0.14 | 74.83 | — |
| 200 | nginx | backend-2 | 107.03 ± 0.21 | 109.97 | 75.50 ± 0.25 | 76.53 | — |
| 200 | haproxy | windows | 87.31 ± 5.61 | 96.11 | 21273.17 ± 220.92 | 21975.38 | 2293.88 |
| 200 | haproxy | ubuntu | 43.67 ± 0.24 | 46.86 | 513.00 ± 1.24 | 520.41 | 1073.93 |
| 200 | haproxy | windows_k6 | 103.26 ± 9.40 | 143.12 | 68.38 ± 0.54 | 77.18 | — |
| 200 | haproxy | ubuntu_k6 | 156.62 ± 0.82 | 168.54 | 73.75 ± 0.94 | 80.70 | — |
| 200 | haproxy | haproxy-lb | 124.61 ± 1.25 | 198.58 | 103.86 ± 0.19 | 104.90 | — |
| 200 | haproxy | backend-1 | 104.66 ± 0.15 | 109.03 | 74.24 ± 0.37 | 75.07 | — |
| 200 | haproxy | backend-2 | 106.18 ± 0.58 | 109.40 | 75.97 ± 0.18 | 77.14 | — |
| 200 | envoy | windows | 82.57 ± 0.31 | 88.66 | 21126.22 ± 56.63 | 21304.80 | 2933.30 |
| 200 | envoy | ubuntu | 43.78 ± 0.15 | 46.21 | 515.87 ± 1.82 | 526.22 | 1068.12 |
| 200 | envoy | windows_k6 | 114.83 ± 3.34 | 166.18 | 69.18 ± 0.25 | 76.07 | — |
| 200 | envoy | ubuntu_k6 | 156.41 ± 0.40 | 165.62 | 74.52 ± 0.14 | 81.32 | — |
| 200 | envoy | envoy-lb | 204.97 ± 1.61 | 214.57 | 85.77 ± 0.85 | 87.39 | — |
| 200 | envoy | backend-1 | 103.36 ± 1.11 | 107.51 | 74.38 ± 0.06 | 75.04 | — |
| 200 | envoy | backend-2 | 105.49 ± 0.08 | 108.37 | 76.17 ± 0.07 | 76.96 | — |

## Nhận xét dùng cho báo cáo

- Ở 10 VUs, RPS trung bình Multi cao hơn Single 7,65–16,36% tùy LB. Độ lệch chuẩn RPS Multi ở mức này từ 553 đến 663 RPS. Với ba lần lặp, chưa thể khẳng định lợi thế ổn định.
- Ở 50, 100 và 200 VUs, Multi ghi nhận RPS thấp hơn và latency trung bình cao hơn Single trên cả ba LB. Riêng 200 VUs, RPS thấp hơn 5,49% với Nginx, 14,88% với HAProxy và 7,20% với Envoy. Latency tăng tương ứng 5,55%, 18,98% và 7,74%. Đây là chênh lệch quan sát giữa hai phiên khác ngày trên cùng laptop.
- Từ B lên C, RPS chung giảm từ 4.592,65 xuống 4.441,10 trong khi độ trễ tăng từ 21,571 lên 44,765 ms. Đây là dấu hiệu thông lượng đã đi ngang khi tăng tải. Nginx đạt RPS trung bình cao nhất ở C. HAProxy có độ lệch chuẩn lớn nhất. Envoy có RPS ít dao động nhưng cả ba lượt C đều có lỗi.
- 14 lỗi Multi đều là HTTP 503 trên Envoy. Xem http_errors.csv để tra thời điểm, client và phản hồi. Không có bằng chứng đủ để kết luận nguyên nhân gốc.

## Giai đoạn C · 200 VUs

Preflight 20261223T090938Z-8504c0243754445ba8f5f92612f00245 đạt. CPU nền Windows 12–27%, RAM khả dụng 3.407 MiB trên Windows và 1.127 MiB trên Ubuntu. 9 warm-up đều OK. Các lượt 001 và 009 cảnh báo CPU Windows. Envoy 003, 005 và 007 có lần lượt 2, 4 và 2 HTTP 503, tổng 2 trên Windows và 6 trên Ubuntu.

CPU Windows trung bình 84,45%, đỉnh 97,54%, RAM còn ít nhất 2.294 MiB. Ubuntu trung bình 44,08%, đỉnh 48,99%, còn ít nhất 1.063 MiB, swap 0. Độ lệch scenario tối đa 29,22 ms, giao trên hợp tối thiểu 99,902%. Hậu kiểm không còn k6 trên hai máy, 5/5 container chạy, không restart hoặc OOM. Cả 10 phép kiểm tra ba LB và hai backend từ hai client trả HTTP 200 đúng payload.

## Tệp dữ liệu

Các bảng có cả CSV UTF-8 và JSON. Dùng run_id cùng id để xác định lượt, vì số thứ tự bắt đầu lại ở mỗi giai đoạn. multi_runs và single_runs lưu từng lượt chính thức. warmups lưu riêng 36 warm-up Multi. summary, clients, resources, comparison là các bảng theo nhóm. totals lưu tổng theo phiên, sources lưu nguồn. Không cộng ABC thêm lần nữa với A, B, C. Tệp gốc nằm trong benchmark/results/multi-client và benchmark/results/rest-matrix theo RUN-ID.
