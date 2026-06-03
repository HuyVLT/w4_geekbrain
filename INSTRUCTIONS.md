# HƯỚNG DẪN VẬN HÀNH & KIỂM THỬ CHATBOT GEEKBRAIN (W4)

Tài liệu này hướng dẫn chi tiết từng bước cách khởi chạy, tương tác và chạy kiểm thử tự động hệ thống Chatbot GeekBrain đáp ứng đầy đủ yêu cầu từ Level 1 đến Level 4.

---

## 1. Khởi chạy Monitoring API (Live Data Source)

Để hệ thống chạy được các câu hỏi Level 3 và Level 4 (cần dữ liệu live từ hệ thống như latency, error rate...), bạn bắt buộc phải bật API giám sát.

Mở một cửa sổ Terminal (PowerShell hoặc Command Prompt) mới và chạy các lệnh sau:

```bash
# Di chuyển vào thư mục chứa code scripts
cd "c:/Project Web/xbrain-learners/w4-geekbrain/scripts"

# Khởi chạy FastAPI server qua cổng 8000
python -m uvicorn monitoring_api:app --reload --port 8000
```

*Lưu ý: Giữ nguyên Terminal này chạy trong suốt quá trình demo hoặc chạy test.*

---

## 2. Khởi chạy Chatbot tương tác (Interactive CLI Mode)

Để trực tiếp trò chuyện và thử nghiệm chatbot (kiểm tra khả năng RAG và Tool call):

Mở một cửa sổ Terminal khác và chạy:

```bash
# Di chuyển vào thư mục dự án
cd "c:/Project Web/xbrain-learners/w4-geekbrain"

# Khởi chạy chatbot CLI
python chatbot.py
```

### Các lệnh đặc biệt trong CLI:
* `clear`: Xóa lịch sử hội thoại (reset bộ nhớ context).
* `exit`: Thoát chương trình.

### Thử nghiệm mẫu:
* **Hỏi thông tin tĩnh (L1/L2):** *"Who leads Team Platform?"* hoặc *"What is PaymentGW's API rate limit?"*
* **Hỏi số liệu live/DB (L3):** *"What was GeekBrain's total infrastructure cost across all services in Q1 2026?"* (Sẽ tự động query SQL trên SQLite database)
* **Hội thoại liên tục (L4 - Memory):** 
  - Turn 1: *"Which service had the highest infrastructure cost in March 2026?"* (AI trả lời: PaymentGW)
  - Turn 2: *"Why did its costs spike that month?"* (AI tự động chuyển "its" thành "PaymentGW" và tìm đọc file Postmortem liên quan).

---

## 3. Khởi chạy Kiểm thử tự động (Automated Verification)

Chúng tôi đã xây dựng sẵn một script kiểm thử tự động `test_chatbot.py` để quét qua các câu hỏi mẫu chuẩn hóa của ban đào tạo từ L1 đến L4, kiểm tra độ chính xác của câu trả lời cũng như ghi lại các tool/SQL query đã thực hiện.

Mở một Terminal và chạy:

```bash
# Di chuyển vào thư mục dự án
cd "c:/Project Web/xbrain-learners/w4-geekbrain"

# Chạy script test
python test_chatbot.py
```

Script này sẽ chạy tự động và in ra kết quả từng lượt bao gồm:
1. **User Question**: Câu hỏi người dùng gửi.
2. **Expected**: Kết quả mong muốn theo giáo trình.
3. **Answer**: Câu trả lời thực tế từ LLM.
4. **Tools Called**: Log các Tool/Hàm Python mà LLM đã tự động gọi để lấy dữ liệu thực tế (chứng minh hệ thống hoạt động thật, không bịa số).

---

## 4. Hướng dẫn lấy dữ liệu cho Evidence Pack (`docs/W4_evidence.md`)

Khi bạn thuyết trình hoặc nộp Evidence Pack, trainer yêu cầu hai thành phần chính cho mỗi level:
1. **Screenshot câu trả lời đúng.**
2. **Log hệ thống chứng minh đã gọi API/SQL thật.**

**Cách làm nhanh nhất:**
1. Hãy chạy kiểm thử tự động `python test_chatbot.py`.
2. Khi Terminal xuất ra các log của Level 3 và Level 4 (có hiển thị `-> [Tool Call] Executing 'query_database' with arguments: ...` và kết quả trả về từ DB), hãy:
   - Chụp màn hình (Screenshot) phần log đó.
   - Sao chép (Copy) đoạn text log đó và dán thẳng vào các mục tương ứng trong file [W4_evidence.md](file:///c:/Project%20Web/xbrain-learners/docs/W4_evidence.md).
