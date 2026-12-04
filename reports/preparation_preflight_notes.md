# Giải thích phần chuẩn bị và Pre-flight

Thực hiện trên nhánh `feat/agent-evaluation-baseline`, ngày 2026-12-04.

## Chuẩn bị

- Đã đọc policy và năm trajectory: `traj_000`, `traj_005`, `traj_008`, `traj_009`, `traj_016`.
- Ghi chú tại `reports/manual_audit_notes.md` có ba raw FAIL và một raw PASS chỉ có hai user turn. Đây là nhận định từ đọc log, chưa thay thế kết quả audit toàn bộ Block 1. Bạn nên đọc lại bằng chứng và diễn giải theo cách hiểu của mình trước khi nộp.
- Máy chưa có Python độc lập trong PATH. Đã dùng Python 3.12.16 đi kèm desktop runtime để tạo `.venv` riêng cho repo.
- Đã cài đúng `numpy==2.4.3`, `matplotlib==3.11.2`, `pyyaml==6.0.4`, `pytest==9.2.0` từ `requirements.lock`; `pip check` không phát hiện dependency hỏng.
- Đã sao chép `.env.example` thành `.env` cho chế độ offline. `.env` và `.venv` được Git bỏ qua; không cần khóa API thật.

## Bốn TODO đã thực hiện

### 1. Budget cap: kiểm tra trước khi bắt đầu attempt

Runner dừng toàn job khi `spent >= max_budget_usd` hoặc `spent + max_attempt_usd > max_budget_usd`. `spent` tính agent lẫn simulator, kể cả retry. `max_attempt_usd` là attempt đắt nhất đã quan sát. Nếu chỉ kiểm tra sau khi chạy, một attempt mới có thể khiến tổng vượt mức cho phép.

Giới hạn của đặc tả: giá lịch sử là ước lượng, ban đầu bằng 0. Một attempt đầu tiên hoặc attempt mới đắt bất thường vẫn có thể vượt ngân sách. Code giữ đúng thuật toán đề yêu cầu; không coi đó là bảo đảm tuyệt đối cho API thật với chi phí không biết trước.

### 2. DB reset: mỗi attempt là môi trường mới

`RetailEnv()` được tạo bên trong vòng lặp attempt, trước khi lấy initial hash. Như vậy cả task mới, trial mới lẫn retry sau 429 đều bắt đầu với DB sạch và clock riêng. Chỉ reset khi đổi task sẽ làm các trial ảnh hưởng nhau; chỉ reset DB trên instance cũ còn có thể giữ clock đã bị thay đổi.

### 3. Pilot validation: kiểm tra điều kiện chạy

`verify_pilot` kiểm tra file log, số task phân biệt, các field bắt buộc và kiểu dữ liệu, status hợp lệ, token counters, initial DB hash và lỗi môi trường. Thông báo lỗi theo từng record kèm task/trial/attempt để truy vết. Boolean không được coi là số nguyên token/trial dù trong Python `bool` kế thừa `int`. Log thiếu, JSON hỏng hoặc record không phải object được trả thành danh sách vấn đề.

Một task có status `fail` vẫn có thể là pilot hợp lệ: agent giải sai bài khác với môi trường chạy hỏng. Ngược lại, status `error` hoặc termination `infra_error` là vấn đề Pre-flight.

### 4. Fallback: đo chuỗi lỗi liên tục

Sắp xếp health events theo timestamp; bắt đầu một streak khi gặp lỗi, cập nhật độ dài bằng thời gian lỗi cuối trừ lỗi đầu, và ngắt streak khi gặp sự kiện thành công. Chỉ fallback khi streak dài nhất **hơn** 15 phút hoặc chi tiêu **vượt** ngân sách. Đúng 15 phút và chi tiêu đúng bằng cap chưa kích hoạt fallback theo luật riêng này; runner vẫn chặn attempt mới khi đã bằng cap.

## Kết quả chạy thật

`reports/preflight.json` ghi:

- `ok: true`; benchmark và harness đều đúng pin.
- Cả ba slice checksum đều đúng; dependencies khớp lockfile.
- `guardrail_problems: []`, `pilot_problems: []`.
- Simulator streak dài nhất 12.0 phút; `use_bfcl_fallback: false`.

`runs/pilot_3tasks/summary.json` ghi ba task, ba trial hoàn thành, ba attempt, chi phí mô phỏng **0.035362 USD** trong cap **2 USD**, `stopped_early: false`.

Pilot outcomes: `retail_000` FAIL, `retail_001` FAIL, `retail_002` PASS. Đây không phải baseline reliability; ba task chỉ dùng kiểm tra đường chạy.

## Sự cố xuống dòng trên Windows

Checkout ban đầu có `core.autocrlf=true`: Git đổi các file LF thành CRLF, khiến hash theo byte không khớp. Đã chứng minh LF cho ra đúng pin/checksum gốc rồi khôi phục các file được bảo vệ về đúng byte trong Git HEAD. `.gitattributes` giữ LF cho benchmark retail, harness và slices. Không đổi nội dung, đáp án, PIN hoặc checksum tham chiếu. So sánh byte trực tiếp với Git HEAD xác nhận các input này giống hoàn toàn.

## Chạy lại trên PowerShell

Từ thư mục repo, không cần activate môi trường:

```powershell
# Cache Matplotlib ở nơi có thể ghi, tránh cảnh báo quyền trong sandbox.
$env:MPLCONFIGDIR = Join-Path $env:TEMP 'lab20-matplotlib'
.\.venv\Scripts\python.exe -m lab20 preflight
.\.venv\Scripts\python.exe -m pytest tests/test_preflight.py tests/test_public.py -k 'pilot or fallback or runner or sha256 or tree_hash or harness_matches or lockfile or checksums or guardrails' -o addopts= -q
.\.venv\Scripts\python.exe -m pip check
```

Kết quả kiểm chứng hiện tại: **24 passed, 19 deselected**. Đã chạy các test này trước sửa để quan sát lỗi và sau sửa để xác nhận. Các test Block 1–3 còn nằm ngoài phạm vi bước này; chưa tuyên bố toàn bộ bài lab pass.
