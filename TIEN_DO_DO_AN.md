# Tiến độ đồ án Load Balancer · chốt 23/12/2026

**Đã chốt triển khai và số liệu.** Chuẩn bị báo cáo Word để in ngày 24/12 và nộp ngày 25/12. Mốc chốt nội dung trước khi phát hành GitHub. Giữ nguyên các lượt lỗi, dữ liệu gốc và cấu hình đã đo.

| Hạng mục | Kết quả đã lưu |
|---|---|
| Dashboard FULL RUN 15/11 | 15/15 PASS, 5 workload × 3 LB, bộ lịch sử riêng |
| Mạng 20/12 | Ping 30/30, RTT TB 0,364 ms. Giữ cả 7 phép đo iperf3 |
| REST Single 20/12 | 36 lượt, 34 OK / 0 WARN / 2 FAILED, 5.098.785 request, 2 khác HTTP 200 |
| Envoy chẩn đoán 20/12 | 3 lượt riêng, 10 phản hồi 503 cờ UC. Chưa xác định nguyên nhân gốc |
| REST Multi 23/12 | A 18, B 9, C 9. Tổng 26 OK / 4 WARN / 6 FAILED, 4.750.580 request, 14 HTTP 503 trên Envoy |
| WRR 3:1 | Cụm Redis riêng, 3.000 ID, 12.000 request, 100% toàn vẹn, 1.038 lượt đọc chéo qua LB. Đối chứng lưu riêng trả 404 ở backend kia |
| Dashboard | Trang Kết quả phân biệt dữ liệu đã lưu và trạng thái trực tiếp. 66/66 kiểm thử đạt, 10 ảnh Edge và 2 ảnh Chrome |
| Rà soát triển khai | Bản sao dự kiến công khai đã kiểm tra Compose, npm ci của tools, sinh chứng chỉ và build 4 image backend dưới tên riêng. Không chạy lại tải hoặc triển khai thay thế dịch vụ đang chạy |

## Tài liệu để bàn giao

- [Tổng hợp kỹ thuật](TONG_HOP_KY_THUAT_BAO_CAO.md), ưu tiên mục 12–18 cho số liệu tháng 12.
- [Bảng và RUN-ID từng phiên](benchmark/results/multi-client/tong-hop-20261223T090952Z-589e9e8e6b2142649dd623f332e5eeb6/TONG_HOP.md) · [WRR](benchmark/WRR_DATA_INTEGRITY.md) · [Mạng](docs/network-baseline-20261220.csv).
- [Triển khai từ máy mới](README.md) · [Ảnh, danh sách bảng và trình tự demo](docs/dashboard-23-12/README.md).
- Bản phát hành dự kiến sử dụng các bảng đã đối chiếu, giữ log và metadata trong kho riêng. Khi chuyển máy cần giữ đúng đường dẫn của 5 tệp Dashboard đọc. Không phục hồi volume Redis từ bảng JSON tổng hợp.

## Chốt Demo WRR ngày 23/12/2026

- [Ảnh dùng cho Word](docs/dashboard-23-12/11-wrr-demo-vi.png) ghi nhận 20 request HTTP qua Nginx, Backend 1 nhận 15 và Backend 2 nhận 5. Redis chỉ xuất hiện trong sơ đồ WRR.
- Đã kiểm tra nút mở WRR Data Integrity, chế độ sáng/tối và tiếng Việt/Anh. Phần toàn vẹn lấy từ kết quả đã lưu. Không chạy lại benchmark.

## Việc còn lại

1. Đưa bảng, ảnh và nhận xét vào Word. Phân biệt 15 lượt tháng 11, 72 lượt REST tháng 12, chẩn đoán riêng và thử nghiệm toàn vẹn. Ghi rõ dùng chung laptop và giới hạn Redis đơn lẻ.
2. Tài khoản SSH và địa chỉ LAN được cấu hình qua biến môi trường, ngoài Git. Chỉ chọn danh sách đã duyệt, tránh thêm toàn bộ thư mục kết quả vào Git.
3. Sao lưu kho minh chứng riêng sang thiết bị thứ hai và đối chiếu SHA-256. Kiểm tra bản clone từ remote sau khi phát hành.
