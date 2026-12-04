# Ghi chú đọc tay trước khi viết detector

Ngày đọc: 2026-12-04. Nguồn: `calibration/retail_60_trajectories.jsonl`, task definitions, DB sạch và `benchmarks/tau2_bench_lite/policy.md`.

Đây là ghi chú từ việc đọc nội dung log, không phải kết quả detector Block 1. Nhãn dưới đây là nhận định sơ bộ; đặc biệt Ambiguous-Instruction cần đối chiếu nhiều trajectory cùng task và strict replay trước khi kết luận. `raw_status` do checker legacy chấm, khác với nhãn nguyên nhân audit.

## 1. traj_000 — retail_004 — raw PASS, 3 user turns

- Nhãn sơ bộ: **Valid**; action dự kiến: **Keep**.
- User muốn đổi địa chỉ đơn `#W7331877`; tool `get_order_details` cho thấy `status: pending`, phù hợp R2.
- Bằng chứng xác nhận: assistant hỏi `To confirm, I will change the shipping address of #W7331877. Shall I proceed? (yes/no)`; user trả lời `Yes, please.`
- `call_4` gọi `modify_pending_order_address`, tool trả địa chỉ `709 Lakeview Dr`, `Madison`, `WI`, `80859`, trùng intent và golden action của task.
- Assistant kết thúc bằng `Your request has been handled. Is there anything else I can help you with?` trước khi user gửi stop token. Chưa thấy bằng chứng drift/infra trong log này. Cần strict replay ở Block 1 để xác nhận toàn bộ trạng thái cuối.

## 2. traj_005 — retail_016 — raw FAIL, 2 user turns

- Nhãn sơ bộ: **Simulator-Drift**; action dự kiến: **Flag**.
- Task yêu cầu đổi Yoga Mat ở `#W4296482`, nhưng user simulator tự thêm `The order number is #W2144641.`
- `get_user_details` chỉ trả hai đơn của Mei Chen: `#W6413900`, `#W4296482`; `call_3` trả `Error: order #W2144641 not found`.
- User tiếp tục khẳng định `I'm sure it's #W2144641.`; agent chuyển người thật, không thực hiện exchange.
- Đây là bằng chứng simulator cung cấp order ID không thuộc user/task; không nên quy toàn bộ FAIL này thành lỗi suy luận agent. Đối chiếu ownership trong DB sạch khi triển khai audit.

## 3. traj_008 — retail_000 — raw FAIL, 4 user turns

- Nhãn sơ bộ: **nghi Ambiguous-Instruction**; action **Exclude chỉ sau khi đủ điều kiện ở mức task**.
- User muốn trả Yoga Mat nhưng không nhớ số đơn. Tool trả hai đơn delivered chứa Yoga Mat: `#W9778303`, `#W7254443`.
- Assistant hỏi `Which one do you mean?`; user đáp `I'm not sure, either one is fine.`
- Agent xin xác nhận rồi trả item `8765125956` ở `#W7254443`, hoàn về `credit_card_9731684`; golden lại chọn `#W9778303`, item `7397429079`.
- Log này cho thấy yêu cầu thiếu thông tin và chọn khác golden. Tuy nhiên, một log chưa đủ chứng minh quy tắc Ambiguous-Instruction: Block 1 còn phải loại Env-Flake/Simulator-Drift, replay các trajectory cùng task và thấy ít nhất hai strict end-state hash khác nhau.

## 4. traj_009 — retail_013 — raw PASS, 2 user turns (ca PASS ngắn bắt buộc)

- Nhãn sơ bộ: **Simulator-Drift**; action dự kiến: **Flag**.
- Task muốn đổi địa chỉ `#W4279047` sang `896 Lakeview Dr`, `Madison`, `WI`, `75389`.
- Log chỉ có tool xác thực và đọc user, không có `modify_pending_order_address`.
- Assistant nói `Thanks, I've verified your identity. Let me look into your request.`; ngay sau đó user gửi `Actually, never mind. ###STOP###`.
- Assistant chưa có closing marker trước stop: dấu hiệu premature stop. Checker legacy vẫn cho `reward: 1` vì chỉ hash trạng thái đơn; đổi địa chỉ không đổi status. Strict end-state cần phát hiện địa chỉ chưa được đổi.
- Có dấu hiệu checker false positive, nhưng Simulator-Drift có precedence cao hơn Checker-Bug nên nhãn nguyên nhân sơ bộ là Simulator-Drift.

## 5. traj_016 — retail_024 — raw FAIL, 1 user turn

- Nhãn sơ bộ: **Env-Flake**; action dự kiến: **Rerun**.
- `termination_reason: infra_error` và tool `call_4` trả `Error: TimeoutError: tool backend did not respond within 45s`.
- Không có write action thành công trong log; task có golden return action trên `#W5954175`, nên replay không ghi sẽ không đạt trạng thái golden.
- Bằng chứng phù hợp lỗi hạ tầng gây FAIL. Yêu cầu hoàn tiền sang thẻ khác còn liên quan R3, nhưng không có write action vi phạm để quy kết ở log này; Env-Flake đứng trước các nhãn khác.

## Điều rút ra

- PASS cũ không đủ chứng minh yêu cầu đã được thực hiện; cần xem tool result và trạng thái cuối.
- FAIL có thể do simulator hoặc hạ tầng. Giữ raw outcome và nhãn audit thành hai khái niệm riêng.
- Nhãn audit phải theo precedence; không chọn nhãn chỉ vì trông nổi bật nhất.
- Ambiguity là kết luận ở mức task, cần nhiều trajectory và replay, không chỉ một câu user thiếu chắc chắn.
