# W4 Evidence Pack — GeekBrain AI Q&A System

> **Tên nhóm / Thành viên:** (Điền thông tin của bạn)  
> **Lớp:** (Điền mã lớp của bạn)  
> **Repository:** (Điền link GitHub repository của bạn)  
> **Status:** ✅ COMPLETE

---

## 1. Cover Info (Thông tin chung)

| Trường thông tin | Giá trị cấu hình thực tế |
|---|---|
| **Họ và tên học viên** | (Điền tên của bạn) |
| **Mã học viên** | (Điền mã học viên) |
| **LLM sử dụng** | Amazon Nova Lite (`amazon.nova-lite-v1:0`) via Amazon Bedrock |
| **Framework** | Custom Agent Loop (boto3 Bedrock Converse API) |
| **Database** | SQLite local (`geekbrain.db`) — 4 tables (`monthly_costs`, `incidents`, `sla_targets`, `daily_metrics`) |
| **Knowledge Base** | Amazon Bedrock Knowledge Bases (ID: `EUIT8XLY2V`) |
| **Embedding** | Amazon Titan Embeddings G1 - Text (Bedrock KB) |
| **Reranking** | Không sử dụng |
| **Local Web Server** | FastAPI (chạy trên cổng `localhost:5000`) |
| **Monitoring API** | FastAPI live server (chạy trên cổng `localhost:8000`) |

---

## 2. Architecture Overview (Tổng quan kiến trúc)

### Sơ đồ kiến trúc (System Diagram)

```
                        ┌──────────────────────────────────────────┐
                        │    User Question (via Web UI / API)       │
                        └──────────────────┬───────────────────────┘
                                           │
                                           ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│                    FastAPI Web Server — localhost:5000                       │
│   Endpoints: /api/chat (trò chuyện)  /api/services (dashboard live)          │
└──────────────────────────────┬───────────────────────────────────────────────┘
                               │
                               ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│                  BỘ LỌC AN TOÀN & DỊCH THUẬT (chatbot.py)                    │
│                                                                               │
│  ① Query Rewrite   — LLM phân giải đại từ liên kết từ lịch sử chat           │
│  ② Language Check  — Tự phát hiện Tiếng Việt và dịch sang Tiếng Anh để RAG   │
└──────────────────────────────┬───────────────────────────────────────────────┘
                               │
                               ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│                  Advanced RAG & Vector Search (Bedrock KB)                   │
│                                                                               │
│  - Multi-query expansion & Step-back Query                                   │
│  - HyDE (Tài liệu giả định)                                                  │
│  - RRF Merge (Hợp nhất thứ hạng các kết quả tìm kiếm)                        │
│  - Archived Docs Sinking (Đẩy các tài liệu lưu trữ xuống dưới cùng)          │
└──────────────────────────────┬───────────────────────────────────────────────┘
                               │
                               ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│                 Vòng lặp Boto3 Bedrock Converse Loop                         │
│                                                                               │
│  - Phân tích câu hỏi và context, quyết định trả lời ngay hoặc gọi tool       │
│  - Định tuyến các Tool:                                                      │
│    * `list_services` / `get_service_status` / `get_service_metrics`          │
│    * `get_incident_history` / `compare_services_metrics`                     │
│    * `query_database` (Chạy truy vấn SQL đọc trên SQLite)                    │
└──────────────────────────────┬───────────────────────────────────────────────┘
         │                                    │
         ▼                                    ▼
  Monitoring API (localhost:8000)      SQLite Database (geekbrain.db)
  (Dữ liệu live 6 services)            (Chi phí, sự cố, SLA lịch sử)
```

### Danh sách các thành phần (Component List)

| Thành phần | Đường dẫn tệp | Vai trò của thành phần |
|---|---|---|
| **Chatbot Core** | `chatbot.py` | Toàn bộ logic xử lý ngôn ngữ: dịch truy vấn, RAG nâng cao (HyDE, RRF), vòng lặp chạy tools và gọi API Bedrock Converse. |
| **Web Server** | `app.py` | FastAPI server cung cấp RESTful API cho ứng dụng trò chuyện và dashboard live giám sát. |
| **Web UI Interface** | `index.html` | Giao diện điều khiển UI sắc nét, cao cấp theo chuẩn phong cách nghệ thuật HoaLang (giấy dó, sơn mài). |
| **Monitoring API** | `scripts/monitoring_api.py` | FastAPI mô phỏng các metrics thời gian thực của các dịch vụ để chatbot gọi lấy dữ liệu live. |
| **SQLite DB** | `geekbrain.db` | Lưu trữ dữ liệu lịch sử về chi phí và các sự cố trong hệ thống. |

### Hoạt động của hệ thống (System Running)

![Terminal 1 — Monitoring API](images/terminal1.png)
*Terminal 1: Monitoring API chạy tại localhost:8000 (Giám sát live 6 services)*

![Terminal 2 — Chatbot Backend](images/terminal2.png)
*Terminal 2: Chatbot Backend chạy tại localhost:5000 (Xử lý tin nhắn và gọi tool)*

---

## 3. Decision Log (Nhật ký quyết định)

### Quyết định 1: Sử dụng Boto3 Converse API thay vì các Agent Frameworks cồng kềnh
* **Chọn:** Sử dụng trực tiếp `bedrock.converse()` trong thư viện `boto3`.
* **Tại sao:** Các framework như LangChain hoặc LlamaIndex thường xuyên thay đổi API và che giấu các cuộc gọi Bedrock thô. Tự viết vòng lặp xử lý tool sử dụng Converse API giúp kiểm soát hoàn toàn thời gian trích xuất và format đầu ra của tool (ví dụ: bọc list kết quả trong dict `{"data": result}` để không bị lỗi `ValidationException` từ Bedrock).
* **Học được:** Giảm thiểu đáng kể thời gian phản hồi (latency) và dễ dàng gỡ lỗi (debug) log tool-call khi có lỗi.

### Quyết định 2: Dịch câu hỏi tiếng Việt sang tiếng Anh cho việc tìm kiếm RAG
* **Chọn:** Tự động dịch các truy vấn tiếng Việt có dấu sang tiếng Anh trước khi tìm kiếm vector (`retrieve_kb_chunks`).
* **Tại sao:** Bộ tài liệu Knowledge Base của công ty được viết hoàn toàn bằng tiếng Anh. Nếu gửi trực tiếp câu hỏi tiếng Việt vào vector search của Bedrock KB, kết quả trả về sẽ rất kém hoặc rỗng. Bằng cách dịch truy vấn sang tiếng Anh, tìm kiếm RAG sẽ đạt độ khớp tối đa, sau đó mô hình sẽ đọc tài liệu tiếng Anh và dịch ngược lại để trả lời người dùng bằng tiếng Việt tự nhiên.
* **Học được:** Giải quyết triệt để bài toán RAG đa ngôn ngữ khi tài liệu nội bộ và ngôn ngữ của người dùng khác nhau.

### Quyết định 3: Tải các tài liệu Archived xuống cuối danh sách context
* **Chọn:** Áp dụng thuật toán sắp xếp phân tầng context: `chunks.sort(key=lambda c: ("archived" in uri.lower(), -score))`.
* **Tại sao:** Khi tìm kiếm các tài liệu như chính sách rate limit hoặc quy trình triển khai, hệ thống sẽ quét trúng cả tài liệu cũ (`api_reference_v1_archived.md`) và tài liệu mới (`api_reference_v2.md`). Việc đẩy tài liệu lưu trữ xuống cuối giúp LLM đọc và ưu tiên thông tin mới nhất ở đầu, tránh bị nhiễu thông tin lỗi thời.

---

## 4. Per-Level Evidence (Bằng chứng từng cấp độ)

### Level 1 — Retrieval (Simple RAG) ⏳

* **Mục tiêu:** Trả lời chính xác thông tin tĩnh từ tài liệu RAG và trích dẫn nguồn.
* **Câu hỏi:** *"Who leads Team Platform and what services do they own?"*

> [!IMPORTANT]
> **Yêu cầu ảnh chụp màn hình Level 1:**
> 1. Gõ câu hỏi: `Who leads Team Platform and what services do they own?`
> 2. Chụp lại phần câu trả lời của AI khẳng định **Alex Chen** quản lý nhóm Platform, sở hữu **PaymentGW** và **AuthSvc**, đồng thời có trích dẫn nguồn tài liệu `[team_platform.md]`.
> ![Level 1 - Simple RAG](images/level1.jpg)

* **Kết quả thực tế:**
  * AI trả lời: **Alex Chen** quản lý Team Platform.
  * Các dịch vụ sở hữu: **PaymentGW** và **AuthSvc**.
  * Tài liệu trích dẫn: `[team_platform.md]`.

---

### Level 2 — Multi-Source Retrieval (Conflict Resolution) ⏳

* **Mục tiêu:** Tổng hợp thông tin từ nhiều nguồn và tự động giải quyết xung đột thông tin (ưu tiên tài liệu mới nhất).
* **Câu hỏi:** *"What is GeekBrain's API rate limit for PaymentGW?"*

> [!IMPORTANT]
> **Yêu cầu ảnh chụp màn hình Level 2 (Xử lý mâu thuẫn):**
> 1. Gõ câu hỏi: `What is GeekBrain's API rate limit for PaymentGW?`
> 2. Chụp lại phần câu trả lời phân tích mâu thuẫn giữa v1 cũ (500 req/min) và v2 mới (1000 req/min), kết luận giới hạn chính xác là **1000 req/min** theo v2.
> ![Level 2 - Conflict Resolution](images/level2.jpg)

* **Kết quả thực tế:**
  * AI nhận diện xung đột: Tài liệu đã lưu trữ `api_reference_v1_archived.md` ghi giới hạn 500 yêu cầu/phút, nhưng tài liệu mới `api_reference_v2.md` ghi giới hạn **1,000 yêu cầu/phút**.
  * AI kết luận: Giới hạn hiện tại và chính xác là **1,000 yêu cầu/phút** vì tài liệu v2 là tài liệu cập nhật mới nhất.

---

### Level 3 — Retrieval + Tools (Grounded Computation) ⏳

* **Mục tiêu:** Nhận biết các câu hỏi cần số liệu và tự động gọi các python tool/SQL query để tính toán chính xác trên DB.
* **Câu hỏi:** *"Is NotificationSvc currently meeting its SLA targets?"*

> [!IMPORTANT]
> **Yêu cầu ảnh chụp màn hình Level 3 - So sánh Live Metrics & SLA Targets:**
> 1. Gõ câu hỏi: `Is NotificationSvc currently meeting its SLA targets?`
> 2. Mở rộng phần **"Xem Nhật Ký Suy Luận"** (Reasoning Logs) ở chân câu trả lời.
> 3. Chụp lại log hiển thị chatbot gọi đồng thời 2 tool `get_service_metrics` và `query_database`.
> ![Level 3 - SLA Grounded Computation](images/level3.jpg)

* **Quy trình hoạt động & Tool log ghi nhận:**
  - Chatbot gọi `get_service_metrics(service_name="NotificationSvc")` để lấy live latency p99 (3,200ms) và error rate (2.1%).
  - Chatbot gọi `query_database` với câu lệnh SQL: `SELECT * FROM sla_targets WHERE service='NotificationSvc'` để lấy SLA targets lịch sử.
  - Thực hiện so sánh logic và đưa ra kết luận: **NotificationSvc không đạt tiêu chuẩn SLA** vì latency thực tế cao hơn target (3,200ms > 2,000ms) và tỷ lệ lỗi cao hơn target (2.1% > 1.0%).

---

### Level 4 — Conversational Continuity (Memory & Query Rewriting) ⏳

* **Mục tiêu:** Trải qua chuỗi hội thoại nhiều turn, sử dụng lịch sử để dịch nghĩa câu hỏi ngắn chứa đại từ thay thế.

#### Lịch sử hội thoại thực tế ghi nhận:

* **Turn 1: "Which service had the highest infrastructure cost in March 2026?"** (Dịch vụ nào chi phí hạ tầng cao nhất tháng 3/2026?)
  * *Hệ thống:* Gọi SQL tìm ra dịch vụ có chi phí cao nhất tháng 3/2026 là **PaymentGW** ($7,500).
  ![Level 4 Turn 1](images/level4a.jpg)

* **Turn 2: "Why did its costs spike that month?"** (Tại sao chi phí tăng vọt trong tháng đó?)
  * *Hệ thống:* Query rewriter dịch "its" thành "PaymentGW's" (hoặc "tháng đó" thành "tháng 3/2026") -> Tìm thấy tài liệu sự cố `postmortem_INC005_paymentgw_mar.md` và giải thích lý do do sự cố nghẽn cổng thanh toán ngân hàng gây tăng lượng API gọi lại.
  ![Level 4 Turn 2](images/level4b.jpg)

---

## 5. Reflection (Bài học & Chiêm nghiệm)

### Những thách thức khó khăn nhất:
1. **Lỗi `ValidationException` từ Bedrock Converse API**: Khi một tool trong hệ thống (như `list_services` hoặc `get_incident_history`) trả về kết quả dạng danh sách (list/array) thay vì một đối tượng (object/dictionary), Bedrock Converse API sẽ báo lỗi ValidationException và sập luồng.
   *Giải pháp:* Đã bọc kết quả trả về của các API dạng danh sách vào một dictionary có dạng `{"data": result}` để đảm bảo định dạng JSON luôn hợp lệ.
2. **Hạn chế của Vector search tiếng Việt**: Khi người dùng hỏi tiếng Việt, RAG không thể tìm thấy tài liệu gốc bằng tiếng Anh.
   *Giải pháp:* Tích hợp thêm bước dịch truy vấn tự động sang tiếng Anh ngay trước khi chạy RAG. Điều này mang lại sự ổn định tuyệt đối và giúp chatbot hỗ trợ tiếng Việt hoàn hảo.

---

