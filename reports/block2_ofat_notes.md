# Giải thích Block 2: OFAT

Ngày chạy: 2026-12-04. Nhánh: `feat/agent-evaluation-baseline`.

## OFAT trả lời câu hỏi gì?

OFAT (One Factor At A Time) phân tích khoảng cách giữa cấu hình local và reference bằng cách chỉ đổi một tầng ở mỗi bước. Cả bốn run dùng cùng 50 task dev gốc, mỗi task hai trial, cùng seed và các guardrail được cung cấp. Mỗi run có 100 kết quả trial cuối cùng; retry không tạo trial mới.

| Run | Harness | Simulator | Model | PASS / trial | pass^1 | Chênh lệch so với run trước |
|---|---|---|---|---:|---:|---:|
| 0 — Local | team | local | team | 43/100 | 43% | — |
| 1 | ref | local | team | 67/100 | 67% | +24 điểm phần trăm |
| 2 | ref | ref | team | 74/100 | 74% | +7 điểm phần trăm |
| 3 — Ref | ref | ref | ref | 90/100 | 90% | +16 điểm phần trăm |

Reference của giảng viên là 90/100; replication residual = reference − Run 3 = **0 PASS**.

## Đọc attribution và waterfall

Gap = 90 − 43 = **47 PASS**, tương đương **47 điểm phần trăm** vì mẫu số là 100 trial.

- Harness: +24 PASS, chiếm **51,1%** gap.
- Simulator: +7 PASS, chiếm **14,9%** gap.
- Model: +16 PASS, chiếm **34,0%** gap.

Tổng số nguyên 24 + 7 + 16 = 47 được kiểm tra trước khi làm tròn tỷ lệ. Không lấy hiệu từ các tỷ lệ đã làm tròn để kiểm tra tổng delta. Trên biểu đồ, thanh xám là điểm tuyệt đối của Run 0/3, thanh xanh là mức tăng tích lũy của mỗi tầng, và đường nét đứt là reference.

**Harness là priority #1** theo độ lớn tuyệt đối của delta. Việc đổi model có cải thiện, nhưng kết quả hiện tại cho thấy thay harness tạo mức tăng lớn hơn trong chuỗi thử nghiệm này.

Đây là delta ròng, không phải số ca được sửa mà không có hồi quy:

| Bước | FAIL/error → PASS | PASS → FAIL/error | Delta ròng |
|---|---:|---:|---:|
| Run 0 → 1 | 27 | 3 | +24 |
| Run 1 → 2 | 7 | 0 | +7 |
| Run 2 → 3 | 17 | 1 | +16 |

## Harness bao gồm những gì?

Harness là lớp tổ chức agent: system prompt, cách đưa kết quả tool vào ngữ cảnh, đọc tuần tự/song song, giữ/tải lại trạng thái và prompt caching. Trong profile được cung cấp, team/ref khác nhau ở nhiều điểm của lớp này, ví dụ team cắt output tool ở 545 ký tự, còn ref không cắt.

OFAT ở đây đo **cả tầng harness**, chưa chứng minh thay riêng một chi tiết như bỏ truncation sẽ thu được toàn bộ +24 PASS. Không chỉnh các profile hoặc prompt đã pin để nâng điểm ở C-M1.

## Vì sao dùng 50 task gốc thay vì 45 task sạch?

OFAT phải so với reference trên cùng task set và n_trials. Reference được công bố cho 50 task gốc × 2. Nếu thay bằng slice sạch từ Audit, hai điểm không còn so sánh trực tiếp. Block 3 baseline sẽ dùng 45 task sạch; hai bước có mục tiêu và tập đo khác nhau.

## Những kiểm tra đã cài đặt

- Tạo plan tích lũy: harness → simulator → model; không làm thay đổi dictionary đầu vào.
- Validate số run, các field, Run 0 không có changed_factor, mỗi transition chỉ đổi một factor đúng tên đã khai báo, mỗi factor đổi đúng một lần. Plan rỗng được truyền rõ ràng bị từ chối.
- Chọn attempt có chỉ số lớn nhất cho mỗi `(task_id, trial)` bất kể thứ tự log. Trial có final status error vẫn tính FAIL.
- Từ chối run dừng sớm vì budget. Đối chiếu tập `(task_id, trial)` thực tế trong log với đủ các cặp được yêu cầu, không chỉ nhìn số dòng hoặc summary. Vì vậy cả bốn run cùng thiếu một cặp cũng bị từ chối.
- Đối chiếu số trial và fingerprint task set với reference; bảo đảm log của các run có cùng cặp task/trial trước khi tạo attribution.
- Xuất bảy dòng: bốn run, gap, reference, residual. Commentary giữ dấu của delta, chia đóng góp theo gap, nêu tầng lớn nhất cùng `priority #1`; gap bằng 0 dùng `N/A` cho tỷ trọng để không chia cho 0.

## Retry và ngân sách

| Run | Attempts gồm retry | Final trials | Chi phí mô phỏng USD | Chạm cap 15 USD? |
|---|---:|---:|---:|---|
| 0 | 104 | 100 | 0.770225 | Không |
| 1 | 104 | 100 | 0.411592 | Không |
| 2 | 105 | 100 | 1.339602 | Không |
| 3 | 102 | 100 | 2.952530 | Không |

Tổng chi phí mô phỏng của một bộ bốn run là 5.473949 USD. Đây là số tính từ log offline, không phải khoản tiền gọi API thật. Không dùng số attempts làm mẫu số pass^1.

## Giới hạn diễn giải

Đóng góp là theo thứ tự harness → simulator → model: delta Simulator được đo khi harness đã là ref; delta Model được đo khi harness và simulator đã là ref. OFAT không đo đầy đủ tương tác hoặc chứng minh các tầng độc lập. Một thứ tự khác có thể phân bổ gap khác; muốn nghiên cứu tương tác cần thiết kế thử nghiệm rộng hơn. Bài này giữ đúng thứ tự và giao thức đã cho.

## Artefact và cách chạy

- `runs/ofat/run0_h-team_s-local_m-team/` và ba thư mục run tiếp theo: results.jsonl, summary.json.
- `reports/ofat_attribution.csv`: điểm và delta theo giao thức.
- `reports/waterfall_gap.png`: biểu đồ đã render và kiểm tra trực quan.
- `reports/ofat_commentary.md`: một đoạn nhận xét theo yêu cầu grader.

Trên PowerShell từ thư mục repo:

```powershell
$env:MPLCONFIGDIR = Join-Path $env:TEMP 'lab20-matplotlib'
.\.venv\Scripts\python.exe -X utf8 -m lab20 ofat
.\.venv\Scripts\python.exe -X utf8 -m pytest tests/test_preflight.py tests/test_audit.py tests/test_ofat.py tests/test_public.py -k 'not (pass_hat_k or cis or costs_resolve or unit_economics or prioritise or classify_failure or budget_cap_rounds or validate_manifest)' -o addopts= -q
```

`-X utf8` tránh lỗi terminal Windows không in được ký tự Δ. Lần chạy đầu không bật UTF-8 đã hoàn thành tính toán và ghi file nhưng lỗi ở lệnh print; chạy lại bằng UTF-8 kết thúc thành công.

Test đã được chạy trước cài đặt và thất bại tại các TODO; sau cài đặt có các kiểm tra plan, retries, budget, coverage sai, reference sai và gap âm/0/dương. Bộ kiểm tra tích lũy cho các phần đã làm: **58 passed, 8 deselected**. Rà soát độc lập không có vấn đề cần sửa và đã đối chiếu raw logs với bảng, commentary và hình. Block 3 chưa triển khai.
