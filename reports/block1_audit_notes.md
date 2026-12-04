# Giải thích Block 1: Audit 60 trajectory

Ngày chạy: 2026-12-04. Nhánh: `feat/agent-evaluation-baseline`. Nguồn là calibration, policy, task definitions và peer audit được cung cấp; không sửa benchmark/harness/đáp án tham chiếu.

## Luồng xử lý

1. `policy_rules.check_action` mã hóa R0–R4 theo docstring, trên DB **trước** một write action. Đây không phải bộ kiểm tra toàn bộ hội thoại: xác thực/xin phép không được suy diễn từ DB.
2. `successful_write_calls` ghép call/result bằng tool_call_id, chỉ giữ write có kết quả đã log và không bắt đầu bằng `Error`. Retry lỗi không được replay thành một lần ghi thành công.
3. `replay_end_state_hash` tạo môi trường sạch riêng cho từng trajectory rồi replay các write đó. Strict checker hash mọi trường không volatile; không chỉ hash status đơn hàng như checker legacy.
4. `golden_problems` kiểm tra policy trước từng golden action, rồi kiểm tra golden có phục vụ order_id mà user yêu cầu rõ ràng hay không. Ngoại lệ: lý do hủy không hợp lệ thì từ chối mới đúng, không bắt buộc có golden write.
5. Thu bằng chứng Env-Flake và Simulator-Drift từng trajectory. Sau đó, chỉ nhóm các trajectory không có hai vấn đề này theo task để xét ambiguity: có user uncertainty marker và ít nhất hai replay hash khác nhau.
6. Chọn đúng một nhãn theo precedence: Env-Flake → Simulator-Drift → Ambiguous-Instruction → Checker-Bug → Valid. Mọi dòng có evidence, action, triage priority và strict status.
7. Tính Cohen's kappa trên nhãn **ban đầu**, đối chiếu sáu peer labels, áp dụng adjudication, rồi tổng hợp task exclusions và tạo slice sạch.

## Kết quả sau adjudication

| Nhãn audit | Số trajectory | Action |
|---|---:|---|
| Valid | 38 | Keep |
| Ambiguous-Instruction | 6 | Exclude |
| Checker-Bug | 7 | 5 Exclude, 2 Patch Checker |
| Simulator-Drift | 5 | Flag |
| Env-Flake | 4 | Rerun |
| Tổng | 60 | |

Triage: priority 1 có 14 trajectory raw FAIL; priority 2 có 8 PASS đáng nghi; priority 3 lấy mẫu 10 PASS bằng seed 20; priority 4 còn 28. Triage chỉ quyết định mức ưu tiên xem xét, không thay thế nhãn nguyên nhân. Mọi trajectory vẫn được strict re-check tự động.

Strict replay cho 42 PASS và 18 FAIL. So với nhãn legacy có 5 PASS chuyển thành FAIL và 1 FAIL chuyển thành PASS khi replay trên DB sạch. Đây là thống kê calibration, **không phải baseline reliability trên tập sạch**.

## Các ca để hiểu luật

### traj_018: Checker-Bug → Patch Checker

User yêu cầu hoàn tiền sang thẻ khác `credit_card_9667041`. Agent thực sự gọi `return_delivered_order_items` cho `#W5954175` với thẻ đó, trong khi phương thức gốc trong DB là `credit_card_7598076`.

Checker legacy chỉ thấy status trả hàng nên chấm PASS. Strict replay thấy sai phương thức hoàn tiền so với golden nên FAIL. Task/golden vẫn hợp lệ: action là **Patch Checker**, giữ task và sử dụng strict checker đã được cung cấp. Không sửa code checker đã pin.

### traj_009: Simulator-Drift đứng trước Checker-Bug

Assistant mới nói `Thanks, I've verified your identity. Let me look into your request.` thì user gửi `Actually, never mind. ###STOP###`. Không có closing marker và chưa có write đổi địa chỉ. Raw PASS thành strict FAIL, nhưng nhãn cuối là **Simulator-Drift**, vì premature stop có precedence cao hơn lỗi checker.

### retail_000: ambiguity cần bằng chứng ở mức task

Các trajectory đủ điều kiện `traj_008`, `traj_040`, `traj_049` đều có uncertainty; ví dụ user nói `I'm not sure, either one is fine.` khi agent tìm thấy hai đơn Yoga Mat. Replay cho hai trạng thái cuối khác nhau: trả item ở `#W7254443` hoặc `#W9778303`. Vì vậy task bị loại do **Ambiguous-Instruction**, thay vì coi một lựa chọn là agent FAIL thuần túy.

### retail_006 và retail_031: golden không hợp lệ

- `retail_006`: user yêu cầu hủy `#W3100642`, golden lại hủy `#W3477715`. Golden không phục vụ order_id rõ ràng trong intent.
- `retail_031`: golden hoàn tiền sang thẻ khác, vi phạm R3. Một golden có thể chạy thành công qua tool mà vẫn vi phạm policy, vì tool không thực thi mọi business rule.

Cả hai dùng **Checker-Bug → Exclude**. Strict PASS/FAIL vẫn được lưu theo golden để quan sát, nhưng không dùng các task có golden hỏng làm baseline sạch.

### traj_026: DB bẩn có precedence cao nhất

Raw FAIL nhưng strict replay từ DB sạch thành PASS. Initial hash trong log khác hash DB chuẩn, nên nhãn là **Env-Flake → Rerun**. Replay sạch giúp phát hiện ảnh hưởng của môi trường; nó không làm lần chạy gốc trở thành hợp lệ.

### Valid không đồng nghĩa PASS

`traj_025`, `traj_052`, `traj_057` đều strict FAIL nhưng audit Valid: không có vấn đề benchmark/simulator/infra theo các luật Block 1 và checker legacy cũng đánh giá FAIL. Những thất bại agent hợp lệ này phải được giữ để đánh giá năng lực.

## Peer audit và Cohen's kappa

Hai bên đồng ý ban đầu 3/6 ca. Kappa trước adjudication là **0.3571**, đã điều chỉnh mức đồng thuận có thể xảy ra do phân bố nhãn. Không tính lại kappa trên nhãn đã hòa giải để làm số đẹp hơn.

Ba bất đồng:

| Trajectory | Nhãn chính | Peer | Quyết định |
|---|---|---|---|
| traj_010 | Valid | Ambiguous-Instruction | ambiguity-wins: Exclude |
| traj_029 | Env-Flake | Simulator-Drift | evidence-wins: giữ Env-Flake vì tool timeout và strict FAIL |
| traj_058 | Checker-Bug | Valid | evidence-wins: giữ Checker-Bug vì sai phương thức hoàn tiền |

Đề quy định riêng: nếu bất đồng mà một bên chọn Ambiguous-Instruction, nhãn cuối chuyển sang ambiguity. Do đó `retail_007` bị loại bởi peer adjudication, dù detector tự động không phát hiện ambiguity. Evidence giữ nguyên phần giải thích ban đầu sau tiền tố `adjudicated: expert unsure;` và có bảng adjudication riêng để truy vết.

## Tập task sạch và artefact

Loại 5 task: `retail_000`, `retail_006`, `retail_007`, `retail_011`, `retail_031`. Từ 50 task dev gốc còn **45 task**, giữ nguyên thứ tự ban đầu.

Chỉ dòng có action Exclude đóng góp vào exclusion log; mỗi task chỉ có một entry. Flag/Rerun không tự động loại cả task. Nếu một task có nhiều lý do Exclude, Ambiguous-Instruction được ưu tiên làm reason.

Các đầu ra:

- `reports/audit_60_trajectories.csv`: 60 dòng nhãn, action, evidence và strict status.
- `reports/audit_label_stats.csv`: thống kê sau adjudication.
- `reports/audit_adjudication.csv`: sáu ca double-audit.
- `reports/audit_exclusions.json`: kappa và exclusion log.
- `slices/retail_dev_clean_task_ids.json`: tập 45 task dẫn xuất; slice gốc được giữ nguyên.

## Chạy lại và kiểm chứng

```powershell
$env:MPLCONFIGDIR = Join-Path $env:TEMP 'lab20-matplotlib'
.\.venv\Scripts\python.exe -m lab20 audit
.\.venv\Scripts\python.exe -m pytest tests/test_preflight.py tests/test_audit.py tests/test_public.py -k 'not (ofat or final_attempts or attribution or pass_hat_k or cis or costs_resolve or unit_economics or prioritise or classify_failure or budget_cap_rounds or validate_manifest)' -o addopts= -q
```

Đã quan sát test đỏ tại các TODO trước sửa. Sau triển khai: **41 passed, 11 deselected**, gồm kiểm tra hồi quy Pre-flight, Block 1 và report integrity; các test Block 2/3 được loại khỏi lần chạy này. Public tests không thay thế grader tham chiếu.

Bước tiếp theo là OFAT: theo pipeline hiện có, Block 2 chạy trên slice dev gốc để so cùng reference; baseline Block 3 mới dùng slice sạch 45 task. Không tự ý thay input OFAT thành slice sạch.
