# Giải thích Block 3: Baseline và Manifest

Ngày thực hiện: 2026-12-04. Nhánh: `feat/agent-evaluation-baseline`. Đây là baseline C-M1 trước khi sửa harness/model cho các sprint tiếp theo.

## Cấu hình đo

Baseline dùng **45 task sạch**, mỗi task **4 trial**, `k=4`; harness **team**, simulator **ref**, model **team**. Cấu hình này khác bốn run OFAT; không so trực tiếp hai tỷ lệ khi tập task và giao thức khác nhau.

Đã hoàn thành **180 trial**, ghi **190 attempt** do retry, có **85 trial giải được**. Không dừng sớm vì cap 15 USD. Các task bị loại ở Block 1 không được đưa lại vào baseline.

## Độ tin cậy

| Metric | Kết quả | 95% CI |
|---|---:|---|
| pass^1 | 47,22% | Wilson: 40,06%–54,50% |
| pass^1 | 47,22% | Bootstrap theo task: 33,89%–60,00% |
| pass^4 | 33,33% | Bootstrap theo task: 20,00%–46,67% |

Với mỗi task có c lần PASS trên n trial, lab dùng `C(c,k) / C(n,k)`, rồi lấy trung bình giữa các task. `pass^4` ở đây yêu cầu **cả bốn lần thành công**, khác `pass@4` đo ít nhất một lần thành công. Có **15/45 task PASS đủ 4 lần**. Task PASS 3/4 lần vẫn có pass^1=0,75 nhưng pass^4=0.

Đường reliability: pass^1=0,4722; pass^2=0,4148; pass^3=0,3722; pass^4=0,3333. Điểm giảm khi yêu cầu nhiều lần thành công liên tiếp chặt chẽ hơn.

Bootstrap lấy mẫu lại **task**, có hoàn lại, 2.000 mẫu và seed 20261203 theo đúng docstring. Wilson áp dụng lên 85 PASS / 180 trial; bootstrap tính trên phân bố giá trị từng task, nên hai khoảng CI khác nhau. Các CI là kết quả theo thủ tục đề quy định; không diễn giải chúng thành bảo đảm agent sẽ đạt một tỷ lệ cố định trong mọi tình huống.

## Chi phí và độ trễ

| Metric | Kết quả |
|---|---:|
| Chi phí target agent, mọi attempt | 1,3636494 USD |
| Overhead simulator, mọi attempt | 1,0714350 USD |
| Tổng một full run | 2,4350844 USD |
| Agent cost / solved trial | 0,0160429 USD |
| Tổng wall-clock trong log | 2.200,772 giây |
| Latency / solved trial | 25,8914 giây |
| P50 latency của solved trial | 12,6180 giây |
| P95 latency của solved trial | 19,3938 giây |

Đây là **chi phí và thời gian mô phỏng offline**, không phải tiền gọi API thật hay thời gian thực mất để chạy chương trình trên máy.

Điểm số lấy final attempt; chi phí cộng tất cả attempts kể cả FAIL/error/retry. Input token đã bao gồm cached input, nên tính tiền bằng `(input − cached) × input_price + cached × cached_price + output × output_price`. Tra giá theo snapshot được resolve từ alias trong log.

Theo định nghĩa lab, cost/solved chỉ dùng **chi phí agent**; overhead simulator được tách riêng. Nếu cộng cả overhead rồi chia 85 thì tổng chi phí đánh giá trên mỗi solved trial khoảng 0,0286481 USD, nhưng đó không phải field `cost_per_solved_task_usd` của đề.

Latency/solved lấy thời gian **mọi attempt, kể cả trial thất bại**, chia 85. P50/P95 chỉ lấy các trial cuối cùng PASS, mỗi trial cộng thời gian tất cả retry của nó. Vì vậy latency/solved lớn hơn P95 trong kết quả này vẫn đúng định nghĩa.

## Phân loại 95 thất bại

Mỗi failed final trial nhận đúng một bucket theo thứ tự: infra/error/max_turns → simulator/uncertainty → unrecovered tool error → policy → truncation không write → context/state → Other. Việc chọn luật đầu tiên tạo phân hoạch MECE; không cộng một failure vào nhiều nhóm.

| Hạng | Bucket | Số ca | Tỷ trọng failure | Fix leverage | Priority score |
|---|---|---:|---:|---:|---:|
| 1 | Harness / Infra Error | 70 | 73,68% | 0,9 | 0,6632 |
| 2 | Tool Schema / Arg Error | 9 | 9,47% | 0,7 | 0,0663 |
| 3 | Policy / Reasoning Violation | 7 | 7,37% | 0,6 | 0,0442 |
| 4 | Context / State Tracking Loss | 8 | 8,42% | 0,4 | 0,0337 |
| 5 | Simulator / Ambiguity Breakdown | 1 | 1,05% | 0,2 | 0,0021 |
| 6 | Other | 0 | 0% | 0 | 0 |

`Other=0%`, đáp ứng ngưỡng ≤15%. Priority là frequency × fix leverage, không chỉ xếp theo số failure. Ví dụ context có nhiều ca hơn policy nhưng leverage thấp hơn nên hạng thấp hơn.

Ví dụ bằng chứng:

- Harness/Infra: **67** ca có `[truncated by harness]` và không successful write; **3** ca termination `infra_error`.
- Tool: `retail_004`, trial 0/1 gọi `modify_pending_order_address` thiếu tham số `address` và không có lần gọi cùng tool thành công sau đó.
- Policy: `retail_024`, trial 0 vi phạm R3 khi hoàn tiền; phải kiểm tra trên DB trước write.
- State: `retail_010`, trial 0/1 chỉ có một successful write trong khi golden có hai action.
- Simulator: `retail_002`, trial 2 user simulator nhắc `#W7351650`, không thuộc user Ethan Wilson.

Chỉ tool error **chưa phục hồi** mới vào nhóm Tool: một lần lỗi rồi có later successful call cùng tool không đủ để kết luận thất bại do schema. Replay policy dùng deep copy DB sạch riêng cho từng record để tránh làm bẩn đầu vào của lần phân loại tiếp theo.

## Gợi ý để bạn tự viết TEAM NOTE

Đây là đề xuất kỹ thuật để bạn xem xét và diễn giải, chưa phải thay đổi đã triển khai hay cam kết kết quả:

1. Harness/Infra: thay truncation cố định bằng biểu diễn tool output giữ đủ trường cần thiết (order IDs, status, items, payment methods), bổ sung xử lý timeout có giới hạn retry/reset. Theo dõi số failure truncation, infra failure, pass^1/pass^4 và chi phí/solved dưới cùng giao thức đóng băng. Mục tiêu đầu tiên là giảm 67 ca truncation; chưa có bằng chứng mọi ca đó sẽ tự động chuyển PASS.
2. Tool Schema/Arg: kiểm tra required fields trước gửi write tool, sinh thông báo sửa tham số thiếu và cho phép retry có giới hạn; ví dụ bắt buộc `address` khi đổi địa chỉ. Theo dõi unrecovered argument failures (baseline 9), recovery rate và reliability; mọi write vẫn cần xác nhận theo policy.

Không sửa harness đã pin trong C-M1. Những đề xuất này thuộc các sprint sau và cần chạy lại cùng protocol để đo tác động.

## Manifest đóng băng những gì?

`baseline_manifest.yaml` lưu định danh NguyenGiaNam, thời điểm có múi giờ +07:00, benchmark SHA, checksum **slice gốc**, số task gốc 50 và số task đánh giá 45, exclusion log, commit SHA thực tế của harness, release pin, prompt hash, model snapshots và sampling params, seed/guardrails/k/n, metrics và installed package versions kèm lockfile hash.

Hai loại hash có vai trò khác nhau: SHA256 file slice trong manifest là hash **byte file**, còn task_set_sha256 của runner là fingerprint tập ID không phụ thuộc thứ tự. Không thay cái này bằng cái kia.

Snapshot target là `acme-agent-8b-2026-10-01`; simulator là `usersim-ref-2026-08-20`. Không dùng alias `*-latest` trong manifest, dù log vẫn ghi alias như đặc tả.

Cap N21–N23:

`2,4350844 × (3 + 3 + 2 + 1) × 1,25 = 27,3946995 USD`.

Làm tròn đến 6 chữ số trước, rồi làm tròn **lên** cent bằng Decimal: **27,40 USD**. Đã có regression test tránh trường hợp float khiến 0,07 USD bị làm tròn nhầm lên 0,08 USD.

Validator kiểm tra timezone, SHA, snapshot, k/n, cap, metric/CI, exclusion reasons và dirty harness; từ chối giá trị NaN/infinity và số âm không hợp lệ. Build từ chối benchmark/slice bị sửa hoặc dependency không đúng lockfile; write chỉ diễn ra sau validation.

## Git và tính tái lập

Harness ban đầu bị Git báo dirty do metadata cũ sau khi khôi phục CRLF thành LF. Đã chứng minh mọi byte trùng HEAD; `git update-index --refresh` chưa đủ, nên đồng bộ index với `git add --renormalize` chỉ trên các input được pin sau khi được cho phép. Không có staged content diff; harness hiện dirty=false và vẫn khớp release pin.

Manifest SHA là commit đang chứa đúng nội dung harness được đo. Code đánh giá/artefact mới trong nhánh này **chưa commit**; cần commit đủ trước khi nộp để người khác tái lập phần triển khai. Không tự ý sửa tay manifest sau freeze.

## Đầu ra và chạy lại

- `runs/baseline_dev/results.jsonl`, `summary.json`.
- `reports/baseline_metrics.json`: metrics đầy đủ chưa làm tròn.
- `reports/failure_breakdown.csv`: một dòng trên mỗi failed trial, có evidence.
- `reports/failure_priority.csv`: xếp hạng cả năm bucket và Other.
- `baseline_manifest.yaml`: contract đã validate, số liệu làm tròn theo đặc tả.
- `report_individual.md`: báo cáo được sinh từ các artefact, còn hai TEAM NOTE để bạn tự diễn giải trước khi nộp. Không coi skeleton này là bài nộp đã hoàn thiện.

```powershell
$env:MPLCONFIGDIR = Join-Path $env:TEMP 'lab20-matplotlib'
.\.venv\Scripts\python.exe -X utf8 -m lab20 baseline
.\.venv\Scripts\python.exe -X utf8 -m lab20 manifest --team NguyenGiaNam
.\.venv\Scripts\python.exe -X utf8 -m lab20 report
.\.venv\Scripts\python.exe -X utf8 -m pytest -o addopts= -q
```

`report` giữ phần TEAM NOTE bạn đã viết và ghi bản generated riêng khi cần; không dùng `--force` nếu muốn giữ nội dung cá nhân. Khi chạy lại baseline để thay số đo, hãy xem đó là quyết định tái tạo contract và kiểm tra báo cáo/manifest liên quan, không chỉnh các số riêng lẻ cho khớp.

Kiểm chứng cuối: **87 test pass**. Rà soát độc lập đã tính lại metrics từ raw logs, kiểm tra từng failed-trial classification, dựng lại manifest với cùng timestamp và đối chiếu integrity; không phát hiện vấn đề cần sửa trong đặc tả Block 3. Public tests vẫn không thay thế grader tham chiếu và phần giải thích trực tiếp với TA.
