# Report C-M1 — NguyenGiaNam

Frozen at `2026-12-04T16:40:11+07:00` · benchmark `tau2-bench-retail` @ `7c1e4b9a2f05` · harness `dac13471cfe4` (git, dirty=False)

## 0. Pre-flight
- Benchmark pin verified: **True** (tree `f41886b8be0205b2…`)
- Harness matches instructor release `3f9d2c61b8a0`: **True**
- Dependencies match requirements.lock: **True** (Python 3.12.16)
- Slice checksums: retail_dev_task_ids.json=True, bfcl_fallback_task_ids.json=True, reference_score.json=True
- Pilot (3 tasks, n=1, cap $2): problems = none
- Fallback to BFCL multi-turn: **False** — Longest simulator failure streak: 12.0 min; does not exceed the 15.0 min threshold.

## 1. Audit of the 60-trajectory calibration slice (Gate 1)
| audit_label | count | share |
|---|---|---|
| Valid | 38 | 0.6333 |
| Ambiguous-Instruction | 6 | 0.1 |
| Checker-Bug | 7 | 0.1167 |
| Simulator-Drift | 5 | 0.0833 |
| Env-Flake | 4 | 0.0667 |

Double audit (6 trajectories = 10 %): Cohen's κ = **0.3571**

| trajectory_id | primary_label | peer_label | final_label | rule |
|---|---|---|---|---|
| traj_010 | Valid | Ambiguous-Instruction | Ambiguous-Instruction | ambiguity-wins |
| traj_024 | Simulator-Drift | Simulator-Drift | Simulator-Drift | agree |
| traj_029 | Env-Flake | Simulator-Drift | Env-Flake | evidence-wins |
| traj_035 | Valid | Valid | Valid | agree |
| traj_040 | Ambiguous-Instruction | Ambiguous-Instruction | Ambiguous-Instruction | agree |
| traj_058 | Checker-Bug | Valid | Checker-Bug | evidence-wins |

Exclusion log (task level):

| id | reason | trajectories |
|---|---|---|
| retail_000 | Ambiguous-Instruction | traj_008 traj_040 traj_049 |
| retail_006 | Checker-Bug | traj_027 traj_032 |
| retail_007 | Ambiguous-Instruction | traj_010 |
| retail_011 | Ambiguous-Instruction | traj_033 traj_048 |
| retail_031 | Checker-Bug | traj_038 traj_046 traj_056 |

> TEAM NOTE — Giải thích một ca Checker-Bug và một ca Simulator-Drift.

**Checker-Bug — `traj_018`, task `retail_024`: checker cũ bỏ sót sai phương thức hoàn tiền.** User yêu cầu trả Water Bottle và hoàn vào thẻ khác. Assistant xác nhận: “To confirm, I will return the Water Bottle from #W5954175 with refund to credit_card_9667041. Shall I proceed? (yes/no)”; user trả lời “Yes, please.” Sau đó `call_6` thực hiện `return_delivered_order_items` với `payment_method_id = credit_card_9667041`, và tool trả `status = return requested`. Tuy nhiên, `payment_history[0]` của đơn ghi phương thức gốc là `credit_card_7598076`. Theo R3, sự đồng ý của user không cho phép hoàn sang một thẻ tín dụng khác; chỉ phương thức gốc hoặc gift card hiện có của user mới hợp lệ.

Checker legacy chỉ hash trạng thái đơn nên cho `reward = 1`, dù trường `return_payment_method_id` sai. Strict replay so sánh toàn bộ trạng thái không volatile với golden nên cho FAIL. Vì task và golden vẫn hợp lệ, kết quả audit là **Checker-Bug → Patch Checker**, giữ task và dùng strict checker v0.3.1 đã có sẵn; không sửa benchmark đã pin. Ca này cho thấy cần phân biệt agent thực hiện sai với checker không phát hiện được cái sai đó. Bằng chứng nằm trong [calibration log](calibration/retail_60_trajectories.jsonl), `trajectory_id = traj_018`, và [bảng audit](reports/audit_60_trajectories.csv).

**Simulator-Drift — `traj_009`, task `retail_013`: user simulator dừng quá sớm.** User muốn đổi địa chỉ đơn `#W4279047`, nhưng log chỉ có xác thực và đọc thông tin user, chưa có `modify_pending_order_address`. Assistant mới nói “Thanks, I've verified your identity. Let me look into your request.” thì user gửi “Actually, never mind. ###STOP###”. Lời assistant ngay trước stop không chứa closing marker `anything else i can help you with`, nên đây là premature stop theo quy tắc audit của lab: simulator kết thúc khi yêu cầu còn chưa được xử lý.

Raw status vẫn là PASS do checker legacy không thấy status đơn thay đổi; strict replay cho FAIL vì địa chỉ chưa được đổi. Dù đồng thời có dấu hiệu checker false positive, **Simulator-Drift có precedence cao hơn Checker-Bug**, nên nhãn cuối là **Simulator-Drift → Flag**. Flag đánh dấu trajectory bị ảnh hưởng bởi simulator, không tự động loại cả task `retail_013`. Bằng chứng nằm ở hai message cuối của `traj_009` trong calibration log. Kết luận premature stop ở đây tuân theo hợp đồng simulator của benchmark; không suy rộng rằng mọi khách hàng thực tế đổi ý đều là lỗi simulator.

## 2. OFAT gap attribution (Gate 2)
| run | harness | simulator | model | trials | passes | pass_1 | delta_passes | delta_pass_1 | attribution |
|---|---|---|---|---|---|---|---|---|---|
| Run 0 (Local) | team | local | team | 100 | 43 | 0.43 |  |  |  |
| Run 1 | ref | local | team | 100 | 67 | 0.67 | 24 | 0.24 | Δ_Harness |
| Run 2 | ref | ref | team | 100 | 74 | 0.74 | 7 | 0.07 | Δ_Simulator |
| Run 3 (Ref) | ref | ref | ref | 100 | 90 | 0.9 | 16 | 0.16 | Δ_Model |
| Gap (Run 3 - Run 0) |  |  |  | 100 |  |  | 47 | 0.47 |  |
| Reference (GV) |  |  |  | 100 | 90 | 0.9 |  |  |  |
| Replication residual (Ref - Run 3) |  |  |  | 100 |  |  | 0 | 0.0 |  |

![waterfall](reports/waterfall_gap.png)

Run 0 pass^1 = 0.4300; Run 3 pass^1 = 0.9000; total gap = +47.00 percentage points. Δ_Harness = +24 PASS (+24.00 pp), share of gap 51.1%; Δ_Simulator = +7 PASS (+7.00 pp), share of gap 14.9%; Δ_Model = +16 PASS (+16.00 pp), share of gap 34.0%. Harness has the largest absolute contribution and fixing it is priority #1. Replication residual (GV reference - Run 3) = +0 PASS (+0.00 pp).

## 3. Dev baseline (Gate 3)
Metadata: domain/SHA = `tau2-bench-retail`/`7c1e4b9a2f05`, N = 45, k = 4, n = 4, simulator = `usersim-ref-2026-08-20`, config = {'harness': 'team', 'simulator': 'ref', 'model': 'team'}

| metric | value | 95% CI |
|---|---|---|
| pass^1 | 0.4722 | Wilson [0.4006, 0.545] |
| pass^4 | 0.3333 | bootstrap [0.2, 0.4667] |

pass^j curve: j=1: 0.472, j=2: 0.415, j=3: 0.372, j=4: 0.333

| unit economics | value |
|---|---|
| attempts (incl. retries) / trials / solved | 190 / 180 / 85 |
| target-agent cost, all attempts (USD) | 1.3636 |
| **cost per solved task (USD)** | 0.0160 |
| **latency per solved task (s)** | 25.89 |
| P50 / P95 latency of solved trials (s) | 12.62 / 19.39 |
| eval overhead — user simulator (USD) | 1.0714 |

### 5-bucket failure breakdown
| rank | bucket | count | share | leverage | priority_score |
|---|---|---|---|---|---|
| 1 | Harness / Infra Error | 70 | 0.7368 | 0.9 | 0.6632 |
| 2 | Tool Schema / Arg Error | 9 | 0.0947 | 0.7 | 0.0663 |
| 3 | Policy / Reasoning Violation | 7 | 0.0737 | 0.6 | 0.0442 |
| 4 | Context / State Tracking Loss | 8 | 0.0842 | 0.4 | 0.0337 |
| 5 | Simulator / Ambiguity Breakdown | 1 | 0.0105 | 0.2 | 0.0021 |
| 6 | Other | 0 | 0.0 | 0.0 | 0.0 |

'Other' share = 0.0% (gate: ≤ 15 %). Top-2 for sprint N21: **Harness / Infra Error**, **Tool Schema / Arg Error**.

> TEAM NOTE — Kế hoạch sửa hai nhóm lỗi ưu tiên trong N21 và cách đo tác động.

**Ưu tiên 1 — Harness / Infra Error: bảo toàn dữ liệu tool và xử lý timeout có giới hạn.** Nhóm này có **70/95 failure (73,68%)**, priority score **0,6632**; trong đó **67 ca** có `[truncated by harness]` và không successful write, **3 ca** kết thúc do `infra_error`. Kế hoạch N21 là thay việc cắt chuỗi output cố định ở 545 ký tự bằng biểu diễn có cấu trúc, giữ đủ trường cần cho quyết định: order ID, status, item/product ID, địa chỉ và payment methods/payment history liên quan. Nếu output còn lớn, tách hoặc lấy bổ sung phần cần thiết thay vì để agent đọc JSON bị cắt giữa chừng; dữ liệu chỉ lấy từ tool result, không lấy từ golden. Với timeout ở thao tác đọc, thêm retry/backoff có giới hạn trong guardrail và budget; không tự động phát lại write có kết quả chưa xác định để tránh ghi trùng.

Metric chính là số trial thất bại vì truncation và số infra failure, với baseline lần lượt **67** và **3**. Kỳ vọng hai số này giảm và `pass^1`, `pass^4` tăng so với **47,22%**, **33,33%**. Đồng thời theo dõi agent cost/solved (**0,0160 USD**), latency/solved (**25,89 giây**) và simulator overhead để xem chất lượng tăng có đi kèm chi phí hợp lý hay không. Giữ thêm số trial không có successful write để tránh nhầm việc lỗi chuyển sang bucket khác là cải thiện. OFAT cho thấy thay cả tầng harness tăng ròng 24 PASS; con số đó chưa chứng minh riêng bỏ truncation sẽ sửa được mọi ca.

**Ưu tiên 2 — Tool Schema / Arg Error: kiểm tra tham số trước write và phục hồi lỗi có kiểm soát.** Nhóm này có **9/95 failure (9,47%)**, priority score **0,0663**. Ví dụ `retail_004`, trial 0 và 1, nhận lỗi `missing 1 required positional argument: 'address'` khi gọi `modify_pending_order_address` và không có lần gọi cùng tool thành công sau đó. Kế hoạch N21 là validate required fields và kiểu dữ liệu theo schema của từng write tool trước khi gửi. Nếu thiếu `address`, agent cần lấy lại địa chỉ từ ngữ cảnh hoặc hỏi user, rồi tạo đủ cấu trúc địa chỉ; không điền giá trị đoán. Khi tool trả lỗi tham số, đưa thông tin lỗi về agent để sửa và thử lại trong giới hạn retry, turn và budget. Nếu nội dung thao tác thay đổi so với phần user đã đồng ý, phải xác nhận lại trước write.

Metric chính là số **unrecovered tool-argument failures**, kỳ vọng giảm từ **9**; bổ sung recovery rate = số trial gặp lỗi write-tool rồi có later successful call cùng tool / số trial gặp lỗi write-tool. Recovery rate cần đi cùng final success rate, vì tool chạy lại thành công chưa bảo đảm task đã giải đúng. Kiểm tra thêm số lỗi policy để bảo đảm sửa schema không tạo write sai nghiệp vụ. Các giá trị kỳ vọng là hướng cải thiện cần đo, chưa phải kết quả đã đạt.

Hai thay đổi được thực hiện trên phiên bản harness N21 sau mốc C-M1. Khi đánh giá, giữ nguyên **45 task sạch, n = 4, k = 4, seed, model/simulator snapshots và các guardrail** của manifest; ghi lại commit/prompt hash mới cho harness N21, thay vì sửa baseline đã đóng băng. So sánh từng thay đổi với baseline, lưu đủ retry và tuân thủ cap **27,40 USD** cho kế hoạch N21–N23. Các số liệu và bằng chứng gốc có trong [failure breakdown](reports/failure_breakdown.csv), [priority matrix](reports/failure_priority.csv) và [baseline metrics](reports/baseline_metrics.json).

## 4. Frozen manifest (Gate 4)
- target model `acme-agent-8b-2026-10-01`, simulator `usersim-ref-2026-08-20`
- system prompt sha256 `d86a2784c728a8b6…`
- protocol k=4, n=4, hard budget cap N21–N23 = **$27.40**
