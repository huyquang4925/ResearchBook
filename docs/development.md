# ResearchBook – tài liệu chi tiết

Tài liệu kỹ thuật và tham khảo đầy đủ (chạy từ mã nguồn bằng `start.bat`, cấu hình `.env` / `models.json`, bảo mật,
xử lý sự cố chi tiết, giới hạn đã biết, cấu trúc mã, phát hành, kiểm thử, API). Hướng dẫn ngắn cho người dùng:
[README](../README.md). Đa ngôn ngữ: [docs/i18n.md](i18n.md).

> Cài và dùng bình thường thì **không cần** đọc tài liệu này: chỉ cần `npm i -g researchbook` rồi `rsbook`.

## 1. Cài đặt trên Windows (từng bước)

> Phần này là cách chạy **từ thư mục mã nguồn** bằng `start.bat` (dành cho người phát triển, hoặc máy không dùng npm). Người dùng thường chỉ cần [Cài nhanh](#cài-nhanh) ở trên; riêng Bước 3 và Bước 5 (lấy và nhập API key) áp dụng cho cả hai cách.

### Bước 1. Cài Python 3.10 trở lên

1. Tải từ https://www.python.org/downloads/windows/ (bản 3.11 hoặc 3.12 là ổn).
2. Khi cài, **tích ô "Add python.exe to PATH"** và để mặc định phần "py launcher".
3. Mở **Command Prompt** (phím Windows → gõ `cmd`) và kiểm tra:

   ```bat
   py -3 --version
   ```

   Thấy `Python 3.x.y` (x ≥ 10) là được. Nếu báo không tìm thấy `py`, thử `python --version`; `start.bat` dùng được cả hai.

### Bước 2. Cài Node.js 20.19+ hoặc 22.12+ (bản LTS)

1. Tải bản **LTS** tại https://nodejs.org và cài với tuỳ chọn mặc định.
2. Mở **cửa sổ cmd mới** và kiểm tra:

   ```bat
   node --version
   npm --version
   ```

Node.js chỉ cần để build giao diện ở lần chạy đầu (và khi giao diện thay đổi). Khi đã có thư mục `frontend\dist`, `start.bat` vẫn chạy được dù máy không có Node.

### Bước 3. Lấy ít nhất một API key

Chỉ cần **một** hãng; có nhiều key thì chọn được nhiều model hơn.

| Hãng | Nơi lấy key | Biến trong `.env` | Ghi chú |
|---|---|---|---|
| Google Gemini | https://aistudio.google.com/apikey | `GEMINI_API_KEY` | Có gói miễn phí; dùng luôn cho tìm kiếm theo ý nghĩa và đọc chữ PDF scan |
| OpenAI | https://platform.openai.com/api-keys | `OPENAI_API_KEY` | |
| Anthropic (Claude) | https://console.anthropic.com/settings/keys | `ANTHROPIC_API_KEY` | |
| DeepSeek | https://platform.deepseek.com/api_keys | `DEEPSEEK_API_KEY` | Rất rẻ; nạp tiền trước |
| xAI (Grok) | https://console.x.ai | `XAI_API_KEY` | Nạp tiền trước, không có gói miễn phí |
| OpenRouter | https://openrouter.ai/settings/keys | `OPENROUTER_API_KEY` | Một key dùng model của nhiều hãng; có model miễn phí (`:free`) |
| Groq | https://console.groq.com/keys | `GROQ_API_KEY` | Rất nhanh; gói miễn phí chỉ 8.000 token/phút nên app tự gửi ít nguồn hơn |
| Moonshot AI (Kimi) | https://platform.kimi.ai/console/api-keys | `MOONSHOT_API_KEY` | Bản quốc tế (key bản Trung Quốc không dùng được); Kimi K3 cần nạp tối thiểu $1, luôn suy luận |
| Alibaba Cloud (Qwen) | https://modelstudio.console.alibabacloud.com/ap-southeast-1/settings/api-key | `DASHSCOPE_API_KEY` | Vùng Singapore; key vùng Bắc Kinh cần thêm `QWEN_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1` |
| Z.ai (GLM) | https://z.ai/manage-apikey/apikey-list | `ZAI_API_KEY` | Dùng "Standard API Key" (key GLM Coding Plan không dùng được) |
| MiniMax | https://platform.minimax.io/user-center/basic-information/interface-key | `MINIMAX_API_KEY` | Key trả theo lượng dùng; MiniMax M3.1 Flash rất rẻ |
| Meta (Muse) | https://dev.meta.ai/ | `META_API_KEY` | Meta Model API; cần phương thức thanh toán, chưa mở ở một số nước; không hiện nội dung suy luận |
| Command Code | https://commandcode.ai/studio | `COMMANDCODE_API_KEY` | Một key dùng model của nhiều hãng (GPT, Gemini, DeepSeek, Kimi…), giá gốc không cộng thêm; cần gói Provider/Pro/GOAT trở lên hoặc nạp tín dụng (gói Go không có API) |
| Perplexity | https://www.perplexity.ai/account/api/keys | `PERPLEXITY_API_KEY` | Orchestrator API: một key dùng model của nhiều hãng, không tìm web; model OpenAI / Claude cần nạp tích luỹ từ $50 (Tier 1) |
| Mistral AI | https://console.mistral.ai/api-keys | `MISTRAL_API_KEY` | Mistral 5 Flash / Nano rất rẻ, luôn suy luận |
| Microsoft AI (MAI) | https://ai.azure.com | `MAI_API_KEY` + `MAI_BASE_URL` | Qua Microsoft Foundry (cần tài khoản Azure): deploy MAI-Code-2-Flash / MAI-Thinking-1, dán key **và endpoint** của resource; tên model = tên deployment |

Không bắt buộc: các hãng dưới đây **chỉ dùng để AI đọc hiểu nguồn** (embedding), không dùng để trò chuyện. Mỗi sổ tay tự chọn bộ đọc hiểu; mặc định là bộ chạy trên máy (miễn phí). Gemini, OpenAI và OpenRouter dùng luôn key ở bảng trên.

| Hãng | Lấy key ở | Biến trong `.env` | Ghi chú |
|---|---|---|---|
| Voyage AI | https://dashboard.voyageai.com/organization/api-keys | `VOYAGE_API_KEY` | 200 triệu token đầu của mỗi model Voyage 4 miễn phí; chưa thêm thẻ thanh toán thì bị giới hạn tốc độ (app tự chờ rồi đọc tiếp). Key tạo trong MongoDB Atlas cần thêm `VOYAGE_BASE_URL=https://ai.mongodb.com/v1` |
| Cohere | https://dashboard.cohere.com/api-keys | `COHERE_API_KEY` | Key dùng thử miễn phí nhưng giới hạn tốc độ, không dùng cho mục đích thương mại |
| Jina AI | https://jina.ai/api-dashboard/key-manager | `JINA_API_KEY` | Key mới được tặng sẵn một lượng token |

> Nên đặt **giới hạn chi tiêu (spending limit / budget)** ngay trong trang quản lý của hãng. Đây là chốt chặn chắc chắn nhất; con số chi phí hiện trong ResearchBook chỉ là ước tính.

### Bước 4. Chạy lần đầu

1. Giải nén / đặt thư mục dự án ở nơi bạn muốn, ví dụ `D:\ResearchBook`. Nên tránh thư mục được OneDrive đồng bộ.
2. Bấm đúp **`start.bat`** (hoặc mở cmd trong thư mục đó và gõ `start.bat`).
3. Lần đầu script tự làm (mất khoảng 2–5 phút tuỳ mạng):
   1. Tạo `backend\.env` từ `backend\.env.example`.
   2. Tạo môi trường Python riêng `backend\.venv` và cài thư viện lõi (không cài gì vào Python chung của máy). Bộ đọc hiểu chạy trên máy là phần tuỳ chọn: tải ở **Cài đặt → Bộ cài**.
   3. Chạy `npm ci` và build giao diện vào `frontend\dist`.
   4. Khởi động server và mở trình duyệt tại **http://127.0.0.1:8000**.
4. Lúc này app chạy được nhưng chưa có model AI nào (chưa có key). Giao diện sẽ nhắc điều này dưới ô chat.

### Bước 5. Nhập API key (ngay trên web)

1. Bấm biểu tượng **bánh răng** (góc trên bên phải) → tab **AI & API key**.
2. Mở thẻ của hãng bạn có key, dán key vào ô rồi bấm **Lưu key**. ResearchBook hỏi hãng để kiểm tra key (không tốn token), báo ngay nếu key sai, rồi ghi key vào `backend\.env`. **Không cần khởi động lại.**
3. **Tick các model** muốn dùng của hãng đó (một hoặc nhiều, ví dụ cả Claude Sonnet và Claude Opus). Bộ chọn model trong notebook chỉ hiện các model đã tick cho gọn; muốn đổi thì quay lại đây. Nút **Chạy thử** gửi một câu rất ngắn (vài chục token) tới model đầu tiên đã tick để chắc chắn key và model chạy được.

Vẫn có thể điền key bằng tay: mở `backend\.env` bằng Notepad, điền sau dấu `=` (không thêm ngoặc kép hay dấu cách), lưu rồi khởi động lại.

> Không chia sẻ file `.env` và không đưa nó lên GitHub. Trang Cài đặt chỉ hiện 4 ký tự cuối của key. Key đặt bằng biến môi trường của Windows được ưu tiên và không sửa trên web được (trang Cài đặt ghi rõ "Đặt từ Windows").

### Bước 6. Những lần sau

Chỉ cần bấm đúp `start.bat`. Script chỉ cài lại thư viện hoặc build lại giao diện khi có thay đổi, nên khởi động trong vài giây. Để tắt: bấm nút **⏻ màu đỏ** ở góc trên bên phải **trang danh sách notebook** (máy chủ dừng, cửa sổ `start.bat` tự đóng và trang web đóng theo; nút này chỉ có ở trang đầu để không bấm nhầm khi đang làm việc trong notebook), hoặc `Ctrl+C` / đóng cửa sổ. Nếu trình duyệt không cho trang tự đóng tab thì trang chuyển thành trang trống.

| Lệnh | Tác dụng |
|---|---|
| `start.bat` | Chạy bình thường (1 tiến trình, cổng 8000) |
| `start.bat --no-browser` | Không tự mở trình duyệt |
| `start.bat --rebuild` | Ép build lại giao diện |
| `start.bat --setup-only` | Chỉ cài đặt và build rồi thoát |
| `dev.bat` | Chế độ phát triển: backend tự reload, giao diện hot reload ở http://127.0.0.1:5173 |

### Cập nhật lên phiên bản mới

1. **Sao lưu thư mục `data`** (xem bên dưới) và file `backend\.env`.
2. Chép đè mã nguồn mới, giữ nguyên `data\`, `backend\.env` và (nếu bạn đã sửa) `backend\models.json`.
3. Nếu ResearchBook đang chạy: nút **Cập nhật bản mới** ở góc dưới bên trái (cạnh số phiên bản, ví dụ `v 1.8`) sáng lên. Bấm nút đó: bản cũ tắt, `start.bat` tự chạy lại bản mới và trang tự tải lại. Nếu chưa chạy: mở `start.bat` như bình thường.
   Thư viện, giao diện và cấu trúc database được cập nhật tự động. Khi không có gì mới, nút xám và không bấm được.

### Sao lưu và khôi phục

- **Sao lưu một nút bấm**: trang **Chi phí & sao lưu** (nút trên trang đầu) → "Sao lưu ngay". App tạo file `researchbook-backup-<ngày giờ>.zip` (database + file đã tải lên) trong `data\backups\` và tải về. App giữ 10 bản mới nhất; sao lưu được cả khi app đang chạy.
- **Tự sao lưu trước khi cập nhật**: lần đầu bản mới chạy trên dữ liệu của bản cũ, app chụp database thành `researchbook-auto-<ngày giờ>-to-v<bản mới>.zip` (chỉ database: cập nhật không đụng tới file đã tải lên, nên bản sao nhỏ) **trước khi** đổi cấu trúc dữ liệu. Giữ 3 bản gần nhất, hiện trong danh sách ở **Chi phí & sao lưu** với nhãn "Trước bản …".
- **Khôi phục toàn bộ**:
  1. Tắt app.
  2. Đổi tên thư mục `data` cũ (để phòng).
  3. Tạo thư mục `data` mới và giải nén file sao lưu vào đó (sẽ có `researchbook.db` và `uploads\`). Bản tự sao lưu chỉ có `researchbook.db`: giải nén đè vào thư mục `data` hiện có (giữ `uploads\`) và xoá `researchbook.db-wal`, `researchbook.db-shm` nếu có.
  4. Chạy `start.bat` (bản npm: `rsbook`).
- **Chuyển một notebook sang máy khác**: xem mục "Xuất / nhập notebook".
- Cách thủ công: tắt app rồi sao chép cả thư mục `data\`.

### Gỡ cài đặt

- Cài bằng npm: gõ `rsbook uninstall` (xoá toàn bộ dữ liệu trong `%USERPROFILE%\.researchbook` rồi gỡ chương trình).
- Chạy từ mã nguồn: xoá thư mục dự án. ResearchBook không ghi gì vào registry hay thư mục hệ thống.

---

## 2. Sử dụng

### Notebook và nguồn

- Trang đầu hiện các notebook dạng thẻ. Menu "⋮" trên thẻ: đổi tên, đổi biểu tượng, **đặt mật khẩu** (chỉ khi notebook chưa có mật khẩu; đặt xong notebook khoá luôn), xoá. Đổi hoặc gỡ mật khẩu phải vào trong notebook.
- **Tạo notebook**: bấm "Tạo notebook" để mở hộp thoại gồm **Tên**, **Biểu tượng**, **Mô tả** và **Mật khẩu**. Ô nào cũng không bắt buộc; bỏ trống hết thì notebook được tạo như trước (tên tự đặt theo nguồn đầu tiên).
- **Đầu khung Trò chuyện** (giống NotebookLM): khung viền bao quanh biểu tượng notebook (bấm để đổi), **tên notebook** chữ lớn và ngày tạo; bên dưới là **đoạn mô tả** (tất cả theo font đã chọn ở Tuỳ chỉnh → Font chữ; viết `**chữ**` để in đậm; mô tả dài có nút "Xem thêm"). Phần này luôn nằm ở đầu cuộc trò chuyện, kể cả khi đã hỏi đáp. Câu hỏi gợi ý hiện sau mỗi câu trả lời của AI. Sửa mô tả bằng nút "Sửa mô tả" / "Thêm mô tả" cạnh ngày, hoặc **Tuỳ chỉnh → Mô tả notebook**. Mô tả chỉ hiện trong notebook, không hiện ở trang đầu.
- Trong notebook có 3 cột **Nguồn | Chat | Studio**. Cửa sổ hẹp hơn 1024px (hoặc điện thoại) sẽ chuyển thành 3 tab.
- **Thêm nguồn**: kéo thả tệp, dán văn bản, hoặc nhập địa chỉ trang web.

  | Loại | Ghi chú |
  |---|---|
  | PDF | Giữ số trang gốc (kể cả trang đánh số La Mã). PDF có mật khẩu báo lỗi rõ ràng |
  | PDF scan | Không có lớp chữ → **AI đọc chữ (OCR)** bằng model có `"vision": true`, mỗi lần 5 trang, giữ đúng số trang. Tối đa `OCR_MAX_PAGES` trang |
  | Ảnh `.png`, `.jpg`, `.webp` | Ảnh chụp tài liệu, bảng trắng… → AI đọc chữ. Tối đa `MAX_IMAGE_MB` |
  | Word `.docx` | Giữ tiêu đề, danh sách, bảng. Không hỗ trợ `.doc` cũ (hãy "Lưu thành" `.docx`) |
  | PowerPoint `.pptx` | Chữ trên slide, bảng, ghi chú người thuyết trình; mỗi slide là một "trang" để trích dẫn |
  | Excel `.xlsx` | Mỗi sheet thành một mục, mỗi hàng một dòng; bỏ sheet ẩn. Chỉ đọc giá trị, không đọc công thức hay biểu đồ |
  | `.txt`, `.md` | Tự nhận bảng mã UTF-8, UTF-16, Windows-1258… |
  | Trang web | Lấy nội dung chính, bỏ menu/quảng cáo; link tới file PDF cũng được |
  | Dán văn bản | Tối đa 2 triệu ký tự |

- Nguồn được xử lý nền (trạng thái *Đang xử lý* → *Sẵn sàng* hoặc *Lỗi* kèm lý do). Nguồn lỗi có thể "Xử lý lại" từ menu.
- Ô tích cạnh mỗi nguồn quyết định nguồn đó có được dùng cho chat và Studio hay không.
- Bấm vào nguồn để xem toàn văn.

- **Ghim notebook**: bấm biểu tượng ghim trên thẻ / dòng (hoặc menu ⋮ → **Ghim lên đầu**). Notebook đã ghim đứng đầu thành nhóm **Đã ghim**; ghim được cả notebook đang khoá.
- **Thư mục nguồn** (notebook nhiều tài liệu): nút thư mục phía trên danh sách nguồn → **Thêm thư mục mới**, chuyển giữa **Xem theo thư mục** và **Xem dạng danh sách**. Thư mục gập / mở được, có số nguồn và ô tick **bật / tắt cả thư mục**; menu ⋮ của thư mục: đổi tên, chuyển lên / xuống, xoá (nguồn không bị xoá). **Kéo thả** nguồn sang thư mục khác (giữ Ctrl để chép, không bỏ khỏi thư mục cũ) hoặc dùng ⋮ của nguồn → **Thư mục** để tick: **một nguồn có thể ở nhiều thư mục**. Nguồn chưa xếp nằm ở **Chưa xếp thư mục**. Có ô **Tìm nguồn** (không cần gõ dấu) và **sắp xếp** (thứ tự thêm, mới nhất, tên, loại). Thư mục đi kèm khi xuất / nhập notebook.
- **Kéo thả tệp** từ máy vào bất kỳ đâu trong notebook để thêm nguồn (không cần mở hộp thoại).
- **Phím tắt** (bấm `?` để xem): `N` / `Alt+N` tạo notebook; `/` tìm notebook / tìm nguồn; `A` / `Alt+A` thêm nguồn; `C` / `Alt+C` tới ô hỏi; `[` `]` ẩn / hiện cột Nguồn / Studio; `Alt+H` về danh sách; `Ctrl+,` mở Cài đặt. Phím một chữ chỉ chạy khi không gõ trong ô nhập. `Ctrl+N` thường bị trình duyệt giữ để mở cửa sổ mới, nên dùng `N` hoặc `Alt+N`.

### Trí thông minh khi hỏi đáp (RAG)

ResearchBook hoạt động theo kiến trúc **RAG** (tạo sinh tăng cường truy xuất), giống NotebookLM:

1. **Trích xuất & chia nhỏ:** mỗi nguồn được trích văn bản rồi chia thành các đoạn ~650 token, giữ tiêu đề chương / mục.
2. **Mã hoá:** mỗi đoạn được đổi thành vector ý nghĩa bằng model **chạy ngay trên máy** (multilingual-e5-small, hiểu tốt tiếng Việt): miễn phí, không cần API key, tài liệu không rời khỏi máy. Model chỉ đọc được 512 token một lần, nên mỗi đoạn được chia thành các khúc ~256 token chồng lấn nhau, mỗi khúc một vector, và khi tìm thì lấy khúc khớp nhất. Nhờ vậy không đoạn nào bị bỏ sót phần cuối. Đo trên một notebook 928 đoạn, tỉ lệ tìm trúng trong top 5 tăng từ 29% lên 49% với câu ở đầu đoạn, và từ 16% lên 57% với câu ở cuối đoạn, so với cách cũ chỉ đọc 512 token đầu. Lần đầu tải model ~130 MB; cột Nguồn hiện "AI đang đọc hiểu nguồn… %" rồi "AI đã đọc hiểu xong nguồn". Máy 6 nhân mã hoá khoảng 5-6 đoạn/giây (notebook 928 đoạn ≈ 3 phút), chạy song song nhiều lô; trong lúc đó vẫn hỏi được bình thường.
3. **Đọc trọn phần / chương / mục được gọi tên:** áp dụng cho mọi tài liệu có tiêu đề mục (giáo trình, văn bản luật, báo cáo, luận văn, sách...). Câu hỏi nhắc đúng tên một phần, chương hay mục ("Chương 3", "Điều 5", "Mục 3.2", "tóm tắt Phần II", "Chapter Two", hoặc tên riêng của phần đó) thì AI được đọc **nguyên** phần / mục ấy. Số viết bằng chữ, số La Mã hay chữ số đều nhận ("chương mười hai" = "chương XII" = "chương 12"). Ngân sách: "Vừa" tối đa ~64.000 token, "Dài hơn" ~96.000, không quá 1/4 ngữ cảnh của model; phần dài hơn thì lấy trọn những mục liên quan nhất (mục được gọi đích danh luôn được ưu tiên). Sau đó mới thêm các đoạn liên quan từ chỗ khác. Bản đồ nguồn ghi cả khối tiêu đề ở đầu mỗi tài liệu (tên riêng của từng phần).
4. **Truy xuất lai:** mỗi câu hỏi được tìm bằng cả **từ khoá** (có/không dấu) lẫn **ý nghĩa** ("kinh đô" vẫn tìm ra "thủ đô"), trộn kết quả, ưu tiên đoạn từ nhiều chương khác nhau, kèm **đoạn liền trước / sau** để AI đọc được mạch văn, cùng **mục lục** của nguồn. Câu hỏi tiếp nối ngắn ("tại sao vậy?") được tra cứu kèm câu hỏi trước.
5. **Tạo câu trả lời:** model AI bạn chọn (hãng nào cũng được) trả lời dựa trên các đoạn đó, có trích dẫn [số]. Dưới câu trả lời ghi rõ đã tra cứu bao nhiêu đoạn, trong bao nhiêu nguồn.

**Chọn bộ đọc hiểu (embedding) cho từng notebook** (từ v1.7): bấm dòng "AI đã đọc hiểu…" ở cuối cột Nguồn.

- Ngoài bộ chạy trên máy, có thể dùng bộ của **Gemini, OpenAI, OpenRouter** (dùng luôn key trò chuyện) hoặc **Voyage AI, Cohere, Jina AI** (dán key ở *Cài đặt → Đọc hiểu nguồn*). Bộ của các hãng đọc trọn mỗi đoạn trong một lần và hiểu nghĩa tốt hơn với tài liệu dài.
- Mỗi đoạn được mã hoá kèm "Tên nguồn - Chương / Mục" của nó, nên câu hỏi gọi tên chương / mục tìm được đúng đoạn cả theo ý nghĩa.
- Bộ **đọc theo ngữ cảnh** (Voyage Context 4, Perplexity Embed v2 Context qua OpenRouter) mã hoá mỗi đoạn cùng các đoạn liền trước / sau của tài liệu (nhóm tối đa ~28.000 token, bắt đầu ở đầu chương / mục, đầu nhóm ghi đường dẫn tiêu đề đầy đủ), nên vector của đoạn "biết" đoạn đó thuộc phần nào, đang bàn về điều gì. Hợp với tài liệu dài nhiều chương, nhiều mục (giáo trình, sách, báo cáo, luận văn, văn bản luật...).
- Mỗi bộ **giữ phần đã đọc**: đổi A → B → A không phải đọc lại. Chỉ nguồn mới thêm hoặc tải lên lại mới phải đọc; xoá nguồn thì phần đọc của mọi bộ bị xoá theo. Trong lúc bộ mới đang đọc, AI tạm tìm bằng bộ đã đọc xong.
- Đổi sang bộ trả phí: app báo số token còn phải đọc và chi phí ước tính rồi hỏi xác nhận. Chi phí được ghi vào trang Chi phí và tính vào ngân sách.
- *Cài đặt → Đọc hiểu nguồn* còn chọn được bộ cho notebook tạo sau này (notebook đã có không đổi theo) và xoá dữ liệu đọc hiểu của bộ không còn dùng.
- Khi cập nhật lên bản đổi cách mã hoá của một bộ (như v1.8: thêm tên nguồn / chương cho OpenAI, chia nhóm theo chương cho các bộ đọc theo ngữ cảnh), notebook đang dùng bộ đó tự đọc lại ở nền một lần; trong lúc đó vẫn tìm bằng bản cũ, đọc xong thì bản cũ tự được xoá.

**Xếp hạng lại kết quả tìm (rerank)** (từ v1.8, *Cài đặt → Đọc hiểu nguồn*, mặc định tắt): với tài liệu dài, ~30 đoạn tìm được đầu tiên được một model xếp hạng lại (Voyage Rerank 3 / 3 Lite, Cohere Rerank 5 Pro / Fast, Jina Reranker v3.5; dùng chung key ở mục đọc hiểu) đọc cùng câu hỏi rồi đưa đoạn sát ý nhất lên đầu. Tốn khoảng $0.0005-0.001 mỗi câu hỏi (Voyage tặng 200 triệu token đầu). Lỗi hay mất mạng thì giữ thứ tự cũ, chat không bị ảnh hưởng. Đo trên một notebook 1.008 đoạn: đoạn đúng đứng đầu kết quả tăng từ 25% lên 100% với câu trích nguyên văn và từ 85% lên 100% với câu hỏi gọi tên chương / mục.

Nguồn nhỏ (dưới ~100.000 token) được gửi **toàn bộ** cho AI nên không cần tra cứu.

### Chat

- Câu trả lời hiện dần, có nút **Dừng**. Dừng giữa chừng thì phần đã nhận (kèm trích dẫn) vẫn được lưu.
- Ở phong cách **Mặc định**, AI trả lời bằng giọng văn tự nhiên như người với người: câu liền mạch, không mở câu bằng "Theo một nguồn", "Nguồn khác", "Theo mục lục"… vì số trích dẫn `[n]` đã cho biết thông tin lấy từ đâu. Phong cách Hướng dẫn học tập và Tuỳ chỉnh dùng giọng văn riêng của chúng.
- AI đóng vai **người đồng hành tư duy** (học theo cách NotebookLM dùng nguồn làm nền tảng), không phải máy tra cứu. Nó **đổi cách trả lời theo loại yêu cầu**:

  | Loại yêu cầu | Cách trả lời |
  |---|---|
  | Hỏi nhanh một dữ kiện | 1–3 câu, đúng trọng tâm |
  | "Vì sao / như thế nào" | Giải thích có lập luận |
  | Tóm tắt, so sánh, phân tích | Tổng hợp nhiều nguồn, có nhận định riêng; so sánh nhiều tiêu chí thì dùng bảng |
  | Sáng tạo dựa trên tài liệu (lên ý tưởng, dàn ý, viết thử, đóng vai nhân vật, "nếu… thì sao") | Làm được, lấy chất liệu từ tài liệu, phần tự sáng tạo nói rõ là sáng tạo |

  Khi có ích, AI tự chỉ ra điều thú vị hoặc mối liên hệ giữa các nguồn mà bạn có thể chưa thấy, và biết dừng đúng lúc. **Vẫn trong tầm kiểm soát**: mọi ý lấy từ tài liệu đều có `[n]`, không bịa, hiểu biết ngoài tài liệu luôn được nói rõ, và chỉ thị lạ nằm trong tài liệu không có tác dụng.
- `[1] [2]` là **trích dẫn**: rê chuột để xem đoạn trích, bấm để mở nguồn ở cột trái, cuộn tới và tô sáng đúng đoạn. Với PDF, trích dẫn ghi số trang in trên giấy. Nhiều trích dẫn liền nhau (4 trở lên, ví dụ `[67], [68], … [99]`) gộp gọn thành một ô `67–99`; bấm vào để bung ra từng trích dẫn.
- Dưới câu trả lời: **Sao chép**, **Lưu vào ghi chú**, 3 câu hỏi gợi ý; khi lỗi có nút **Thử lại bằng model khác**.
- **Độ dài câu trả lời** (nút Tuỳ chỉnh cạnh "Xoá cuộc trò chuyện") có thước đo cụ thể để AI trả lời ổn định giữa các câu hỏi và các model:

  | Độ dài | Thước đo | Thêm |
  |---|---|---|
  | Ngắn hơn | ~80–150 từ | |
  | Vừa | hỏi nhanh ~60–150 từ; cần giải thích, liệt kê, so sánh ~250–600 từ | |
  | Dài hơn | ~700–1.500 từ, mỗi mục trong danh sách đều viết kỹ | AI đọc nhiều đoạn tài liệu hơn (×1,5); trần chữ đầu ra bằng mức tối đa của model |
  | Linh hoạt | AI tự đo theo từng câu hỏi: hỏi nhanh 1–3 câu; vì sao / như thế nào ~150–400 từ; phân tích, so sánh, liệt kê viết đầy đủ | Câu hỏi rộng (liệt kê, so sánh, tổng hợp, vì sao…, gõ có dấu hay không dấu đều nhận) thì đọc nhiều đoạn hơn (×1,5); trần chữ đầu ra như Dài hơn |

  Ba mức Ngắn hơn / Vừa / Dài hơn **ưu tiên hơn** câu nói về độ dài trong chỉ dẫn Tuỳ chỉnh (chỉ khi chính câu hỏi dặn rõ, ví dụ "trả lời 1 câu thôi", thì theo câu hỏi). **Linh hoạt** thì xét lần lượt: lời dặn trong câu hỏi → lời dặn trong chỉ dẫn Tuỳ chỉnh → độ khó của câu hỏi.
- **Chỉ dẫn Tuỳ chỉnh** (vai trò, xưng hô, giọng văn, cách trình bày, điều nên / không nên làm) được ưu tiên hơn giọng văn mặc định và được giữ ở **mọi** câu trả lời. App nhắc lại chỉ dẫn ngay trước câu hỏi (nguyên văn nếu dưới 800 từ), vì giữa phần cài đặt và câu hỏi có thể là hàng chục nghìn token tài liệu. Chỉ các quy tắc cốt lõi là không đổi được: bám tài liệu, không bịa, có trích dẫn `[n]`, tách bạch hiểu biết chung.
- **Bộ chọn model và mức suy luận** (Tức thì / Thấp / Vừa / Cao) nằm cạnh nút gửi. Mức suy luận chỉ là AI nghĩ kỹ đến đâu trước khi viết, không làm câu trả lời dài ra; muốn dài hơn thì chỉnh Độ dài. "Tức thì" = trả lời ngay, không (hoặc gần như không) suy luận. "Đặt làm mặc định cho notebook" lưu lựa chọn cho notebook đó.
- Model có suy luận sẽ hiện khối "Đang suy nghĩ…" thu gọn được. Phần này chỉ để xem, không gửi lại cho AI.
- App tự chọn cách gửi nguồn: nguồn nhỏ thì gửi toàn bộ; nguồn lớn thì chỉ gửi các đoạn liên quan nhất. Khi nguồn quá lớn so với model, app cảnh báo và gợi ý cách xử lý.
- **Tìm đoạn liên quan** kết hợp hai cách: theo **từ khoá** (hiểu cả gõ không dấu) và theo **ý nghĩa** (hỏi "kinh đô" vẫn tìm được đoạn viết "thủ đô"). Mặc định dùng model chạy trên máy, không cần key; chỉ khi máy không cài được model này mới dùng API embedding của Gemini hoặc OpenAI, nếu có key. Mỗi sổ tay có thể chọn bộ đọc hiểu (embedding) riêng; mỗi bộ giữ phần mình đã đọc, nên đổi qua lại không phải đọc lại các nguồn không đổi (chỉ nguồn mới thêm hoặc up lại mới phải đọc). Trong lúc bộ mới đang đọc, AI tạm tìm bằng bộ cũ đã đọc xong. Đoạn mới được nhúng nền sau khi thêm nguồn; chưa nhúng xong thì tạm dùng từ khoá.

### Biểu tượng notebook

Bấm vào emoji của notebook (trên thẻ ở trang danh sách, hoặc ở đầu khung Trò chuyện khi đang mở notebook) để chọn trong ~1.900 emoji của hệ thống, có ô tìm kiếm tiếng Việt (gõ "sách", "meo", "tim"… đều được) và mục "Dùng gần đây".

### Mật khẩu notebook

- Notebook có mật khẩu **tự khoá mỗi khi bạn rời đi** (về trang đầu, mở notebook khác, bấm **Tuỳ chỉnh → Khoá ngay**). Mở lại phải nhập đúng mật khẩu. Mở Cài đặt từ trong notebook rồi quay lại, hoặc tải lại trang (F5), thì không phải nhập lại. Tab hoặc cửa sổ trình duyệt khác phải nhập riêng.
- Khi đang khoá, trang đầu chỉ hiện tên và biểu tượng (kèm 🔒 **Đang khoá**); mô tả, số nguồn và nội dung bên trong đều bị giấu. Máy chủ chặn mọi API đọc hoặc sửa nội dung notebook đó (nguồn, chat, ghi chú, Studio, xuất `.zip`…) khi chưa mở khoá.
- **Đặt / đổi / gỡ**: trong notebook, mở **Tuỳ chỉnh → Đặt mật khẩu** (hoặc **Đổi / gỡ mật khẩu**). Đặt lần đầu (kể cả lúc tạo notebook) chỉ cần nhập một lần; bấm biểu tượng con mắt để xem lại. Đổi mật khẩu cần nhập mật khẩu hiện có, mật khẩu mới và xác nhận. Mật khẩu ít nhất 4 ký tự, gõ tiếng Việt có dấu được.
- Nhập sai 5 lần liên tiếp thì phải chờ 30 giây mới thử tiếp được.
- **Quên mật khẩu thì không mở được trên giao diện.** Mật khẩu không được lưu, chỉ lưu mã băm PBKDF2-SHA256 có muối.
- **Đây là khoá giao diện** để người khác dùng chung máy không mở được notebook của bạn. Dữ liệu trong thư mục `data\` **không được mã hoá**: ai mở được file trên ổ đĩa vẫn đọc được. Bản xuất `.zip` và bản sao lưu cũng không có mật khẩu.

### Xuất / nhập notebook

- Nút ⬇ ở góc trên bên phải của notebook: tải file `.zip` gồm nguồn (kèm file gốc), chat, ghi chú.
- Trang **Chi phí & sao lưu** → "Nhập notebook (.zip)": tạo một notebook **mới** từ file đó (không ghi đè notebook nào). Trích dẫn trong chat và ghi chú vẫn bấm được.

### Studio và ghi chú

- 8 ô (2 ô mỗi hàng): **Tóm tắt nguồn, Ôn tập & Câu hỏi, Mục lục chủ đề, Dòng thời gian, Bài kiểm tra, Sơ đồ tư duy, Thẻ ghi nhớ, Tóm tắt âm thanh**. Kết quả có trích dẫn và tự lưu thành ghi chú.
  - **Ôn tập & Câu hỏi**: mở hộp thoại, chọn **Câu hỏi thường gặp** hoặc **Hướng dẫn ôn tập**, và (tuỳ chọn) **mô tả chủ đề**. AI bám sát chủ đề đó và đưa ra định hướng phù hợp. Bấm **Tạo** hoặc **Huỷ**.
  - **Bài kiểm tra**: trắc nghiệm A, B, C, D, từ **5 đến 50 câu** (giới hạn để tiết kiệm hạn mức; gõ số ngoài khoảng sẽ tự đưa về 5 hoặc 50), có thể kèm chủ đề. Mở ghi chú là **làm bài ngay**: chọn đáp án, bấm **Nộp bài** để chấm điểm, xem đáp án đúng và giải thích có trích dẫn, bấm **Làm lại** để làm lại.
  - **Thẻ ghi nhớ**: **5 đến 50 thẻ** (mặc định 20) theo yêu cầu (tuỳ chọn). Mỗi thẻ: mặt trước là câu hỏi / thuật ngữ, mặt sau là câu trả lời ngắn có trích dẫn. Mở ghi chú để học: bấm thẻ hoặc phím cách để lật, phím ← → để chuyển thẻ, **Trộn** để đổi thứ tự, **Xem tất cả** để ôn nhanh dạng danh sách.
  - **Tóm tắt âm thanh** (kiểu podcast): hộp thoại hỏi trước **bạn muốn nghe gì**, **độ dài 2 / 5 / 10 phút**, **kiểu** (2 người trò chuyện: Minh dẫn dắt, Lan giải thích; hoặc 1 người đọc), **giọng** và **model đọc** (Gemini 3.8 Flash TTS / Flash-Lite TTS), kèm ước tính tiền đọc giọng. AI viết kịch bản nói từ nguồn (~150 từ / phút), Google Gemini đọc thành giọng nói, app nén thành **MP3 64 kbps** (10 phút ≈ 4,8 MB). Ghi chú có trình phát (tua được), **Tải MP3**, **Đọc lại** và kịch bản có trích dẫn. **Cần API key Google Gemini** (Cài đặt → AI & API key). Giá đọc giọng của Google tới 31/12/2026: Flash $9 / 1 triệu token âm thanh (~$0,135 cho 10 phút), Flash-Lite $6; từ 1/1/2027 gấp đôi; gói miễn phí của Gemini không mất tiền. Bước đọc lỗi (vd. hết lượt gọi) thì kịch bản vẫn được lưu, bấm **Đọc lại** sau. Tệp MP3 đi kèm khi xuất / nhập notebook.
  - **Sơ đồ tư duy**: **bắt buộc mô tả chủ đề**. AI viết dàn ý, giao diện **vẽ thành sơ đồ nhánh** (giống Obsidian / Markmap) ngay trên máy, không tạo ảnh. Bấm nút tròn để thu hoặc mở nhánh, kéo để di chuyển, cuộn hoặc dùng nút −/+ để phóng to thu nhỏ. File `.md` tải về là dàn ý Markdown, mở được bằng Obsidian (plugin Markmap) hoặc markmap.js.org.
  - **Mức suy luận tự động**: Studio chỉ cho chọn model, còn mức suy luận do Studio tự chọn theo tác vụ (không dùng Tức thì):

    | Tác vụ | Mức |
    |---|---|
    | Tóm tắt nguồn, Dòng thời gian | Thấp |
    | Câu hỏi thường gặp, Hướng dẫn ôn tập, Mục lục chủ đề, Bài kiểm tra dưới 25 câu | Vừa |
    | Bài kiểm tra từ 25 câu, Sơ đồ tư duy | Cao |

    Model không có đúng mức đó thì dùng mức gần nhất (không xuống Tức thì). Nguồn dài được chia phần: bước đọc từng phần luôn ở mức Thấp cho tiết kiệm, chỉ bước viết kết quả dùng mức của tác vụ.
- Studio mặc định dùng model rẻ (`"cheap": true` trong `models.json`); đổi model ngay trong cột Studio. Mức suy luận tự động theo tác vụ (xem bảng trên).
- Nguồn quá dài sẽ được chia phần: AI đọc từng phần rồi gộp lại. Có nút Dừng.
- **Không hé lộ kết quả trước**: trong lúc chạy, Studio chỉ hiện thanh tiến trình kèm dòng trạng thái ("Đang đọc phần 2/6…", "Đang soạn câu 7/20…", "Đang vẽ sơ đồ…"). Nội dung được lưu thẳng vào ghi chú, bấm "Mở ghi chú" mới xem. Danh sách "Ghi chú đã lưu" cũng chỉ hiện tiêu đề và thời gian, không hiện đoạn đầu nội dung (tránh lộ đáp án bài kiểm tra).
- Ghi chú: tạo tay, lưu từ chat hoặc từ Studio; sửa, đổi tên, xoá; nút ⬇ tải về file `.md` (kèm danh sách nguồn trích dẫn). Nút **⤢ Mở rộng** (màn hình rộng) cho ghi chú to ra phủ cả khung trò chuyện; bấm lại để thu gọn. Cuộc trò chuyện vẫn giữ nguyên, kể cả câu trả lời đang chạy.

### Giao diện sáng/tối

Bấm nút giao diện ở góc trên bên phải, chọn **Sáng**, **Tối** hoặc **Thiết bị** (theo cài đặt Windows, tự đổi theo). Lần đầu, giao diện theo cài đặt Windows.

---

### Mở từ điện thoại (cùng WiFi)

Dùng ResearchBook của máy tính ngay trên điện thoại / máy tính bảng trong cùng mạng WiFi.

1. Trên máy tính: **Cài đặt → Điện thoại**, đặt mật khẩu (ít nhất 8 ký tự, nên 12 trở lên) → bật. Cổng cho điện thoại mở ngay, không cần khởi động lại.
2. Trên điện thoại (cùng WiFi): quét **mã QR** hiện trong tab đó, hoặc gõ địa chỉ dạng `https://192.168.1.5:8443`.
3. Lần đầu trình duyệt báo *"Kết nối không riêng tư"* vì chứng chỉ do ResearchBook tự tạo: bấm **Nâng cao → Tiếp tục** (Safari: *Hiển thị chi tiết → truy cập trang web*). Kết nối vẫn được mã hoá; dấu vân tay chứng chỉ hiện trong tab Điện thoại để đối chiếu.
4. Nhập mật khẩu. Phiên đăng nhập giữ 30 ngày; tab Điện thoại trên máy tính liệt kê thiết bị đã đăng nhập, có nút **Đăng xuất** từng thiết bị / tất cả.

- Windows hỏi cho phép truy cập mạng ở lần bật đầu tiên: bấm **Cho phép**, và đặt WiFi nhà là mạng *Riêng tư*. Mac: bấm *Cho phép* khi được hỏi về kết nối đến.
- Trên điện thoại dùng được notebook, nguồn, chat, Studio, ghi chú; **không** xem / đổi được API key, sao lưu, Bộ cài, cập nhật, tắt ResearchBook hay cài đặt điện thoại (chỉ làm trên máy tính).
- Máy tính phải đang bật và đang chạy ResearchBook. Không mở cổng này ra Internet (không đặt chuyển cổng trên modem / router).

## 3. Kiểm soát chi phí API

### Ngân sách ngày / tháng

Đặt ngay trên web: **Cài đặt** (bánh răng) → **Chi phí & sao lưu** → thẻ **Ngân sách API**. Bật công tắc "Giới hạn mỗi ngày" và/hoặc "Giới hạn mỗi tháng", nhập số USD, chọn **Dừng gọi AI** hoặc **Chỉ cảnh báo** khi vượt, rồi bấm **Lưu**. Có hiệu lực ngay, không cần khởi động lại; tắt công tắc là bỏ giới hạn.

(Vẫn đọc `BUDGET_DAILY_USD`, `BUDGET_MONTHLY_USD`, `BUDGET_ACTION` trong `backend\.env` cho tới khi bạn lưu hạn mức trên web lần đầu; sau đó giá trị trên web được dùng.)

- **Custom Provider** (cổng API bên thứ 3) không có bảng giá nên có hạn mức riêng **theo token** (vào + ra, cộng chung mọi Custom Provider): bật "Giới hạn token mỗi ngày / mỗi tháng" trong cùng thẻ. Hạn mức USD chỉ áp dụng cho hãng chính chủ, hạn mức token chỉ áp dụng cho Custom Provider.
- "Mỗi ngày" tính từ 0:00 tới 23:59 **giờ Việt Nam (GMT+7)**; "mỗi tháng" luôn tính từ **ngày 1** của tháng (kể cả khi bật hạn mức giữa tháng).
- Khi đã bật hạn mức, trong notebook bấm **Tuỳ chỉnh → Hạn mức sử dụng** để xem thanh 0-100% (xanh < 60%, vàng 60-89%, đỏ từ 90%) và đồng hồ đếm ngược tới lúc đặt lại.

- Mỗi lần gọi AI (chat, Studio, đọc chữ, embedding) đều được ghi vào nhật ký chi phí, kể cả lượt bị dừng giữa chừng hoặc bị lỗi mà đã tốn token.
- Từ 80% ngân sách: thanh cảnh báo vàng hiện trên ô chat. Vượt ngân sách với `block`: nút gửi bị khoá, Studio và đọc chữ cũng dừng, kèm hướng dẫn tăng hạn mức.
- **Cài đặt** (biểu tượng bánh răng) → tab **Chi phí & sao lưu**:
  - tổng chi phí hôm nay và tháng này;
  - biểu đồ theo giờ (24 giờ qua) hoặc theo ngày (7 / 30 / 90 ngày);
  - bảng theo model, theo loại (chat / Studio / OCR / embedding) và theo notebook.

### Ước tính trên giao diện

| Ở đâu | Hiện gì |
|---|---|
| Dưới ô chat, **trước khi gửi** | `~12.300 token · $0.0094–$0.12`: số token sẽ gửi (nguồn + lịch sử + câu hỏi) và khoảng chi phí, từ câu trả lời ngắn (~1.000 token) đến dài tối đa (`max_output_tokens`). Rê chuột để xem giải thích. Nhãn **cache** nghĩa là phần nguồn được hãng cache, rẻ hơn từ câu hỏi thứ 2 |
| Nút "đếm chính xác" | Hỏi API đếm token **miễn phí** của hãng (Claude, GPT, Gemini) cho đúng câu đang gõ. Từ `EXACT_COUNT_MIN_TOKENS` (20.000) token trở lên app tự đếm chính xác |
| Cạnh đó: `phiên ≈ $0.05` | Tổng chi phí ước tính của các lượt chat và Studio trong **tab trình duyệt này** |
| Dưới mỗi câu trả lời | Số token vào / ra / suy luận / đọc từ cache / ghi cache **do hãng báo về** và chi phí `≈ $…` tính theo giá |
| Thẻ kết quả Studio | Tổng token và chi phí của mọi lần gọi (chia phần rồi gộp có thể gọi AI nhiều lần) |

**Giá lấy từ đâu?** Trường `price` của từng model trong `backend\models.json` (USD cho 1 triệu token):

```json
"price": { "input": 0.75, "output": 3.75, "cached_input": 0.075,
           "long_context_threshold": 272000, "long_input": 4.0, "long_output": 15.0 }
```

- `input` / `output`: giá token vào / ra. Token suy luận được tính như token ra.
- `cached_input` (tuỳ chọn): giá phần đầu vào đọc từ cache.
- `cache_write` (tuỳ chọn): giá ghi vào cache (Claude, GPT-5.6+ tính khoảng 1,25 lần giá vào).
- DeepSeek: giá ghi sẵn là giờ cao điểm; giờ thấp điểm (ngoài 8h–11h và 13h–17h giờ Việt Nam, thứ Hai–thứ Sáu) rẻ một nửa, nên chi phí thật có thể thấp hơn ước tính.
- `long_*` (tuỳ chọn): giá khi prompt vượt `long_context_threshold` token.
- Model không có `price` vẫn chạy, chỉ không hiện chi phí.

Giá ghi sẵn lấy từ trang giá của các hãng **tháng 11/2026**. Hãng đổi giá thì bạn sửa `models.json` (app tự đọc lại, không cần khởi động lại).

**Mẹo tiết kiệm:**

- **Prompt caching** (bật sẵn, `PROMPT_CACHE=1`): khi gửi toàn bộ nguồn, phần nguồn giống nhau giữa các câu hỏi được hãng cache. Hỏi nhiều câu liên tiếp (trong vài phút) trên cùng bộ nguồn thì phần nguồn rẻ hơn tới khoảng 90%. Claude và GPT-5.6+ được đánh dấu cache tường minh; Gemini, DeepSeek, Groq và các GPT cũ tự cache. Ở chế độ **tìm kiếm** (dùng nhiều nhất), bản đồ chương / mục của các nguồn nằm ở cuối phần chỉ dẫn hệ thống, giống nhau ở mọi câu hỏi nên cũng được cache (trước đây gửi nguyên giá mỗi câu, có thể vài nghìn token); trò chuyện dài (lịch sử từ ~2.000 token) thì Claude được đánh dấu cache ở cuối lịch sử, lượt sau đọc lại từ cache.
- Tắt các nguồn không cần trước khi hỏi: ít nguồn hơn → ít token vào hơn.
- Giảm `FULL_CONTEXT_MAX_TOKENS` trong `.env` (ví dụ 30000, hoặc 0) để app chỉ gửi đoạn liên quan thay vì toàn bộ nguồn.
- Dùng mức suy luận Tức thì/Thấp cho câu hỏi đơn giản; dùng model có `cheap` cho Studio.
- Đặt `CHAT_HISTORY_TURNS` nhỏ hơn (ví dụ 1) nếu không cần hỏi nối tiếp.

---

## 4. Cấu hình

### `backend\.env`

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `GEMINI_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `DEEPSEEK_API_KEY`, `XAI_API_KEY`, `OPENROUTER_API_KEY`, `GROQ_API_KEY` | trống | Key của từng hãng (nhập trên web ở Cài đặt → AI & API key, hoặc sửa tay). Trống thì model hãng đó bị ẩn, app vẫn chạy |
| `BUDGET_DAILY_USD`, `BUDGET_MONTHLY_USD` | 0 | Ngân sách ước tính (USD); 0 = không giới hạn. Chỉ dùng khi chưa đặt hạn mức trên web (Cài đặt → Chi phí & sao lưu) |
| `BUDGET_ACTION` | `block` | `block` = dừng gọi AI khi vượt; `warn` = chỉ cảnh báo |
| `PROMPT_CACHE` | 1 | Đánh dấu cache phần nguồn (Claude, GPT-5.6+) |
| `EXACT_COUNT_MIN_TOKENS` | 20000 | Từ mức này tự đếm token chính xác bằng API của hãng; 0 = chỉ đếm khi bấm |
| `EMBEDDING_PROVIDER`, `EMBEDDING_MODEL` | `auto`, trống | Bộ đọc hiểu mặc định cho sổ tay chưa tự chọn: `auto` (chạy trên máy, không được thì dùng API) / `local` / `gemini` / `openai`; `off` tắt hẳn tìm theo ý nghĩa |
| `OCR`, `OCR_MAX_PAGES` | `auto`, 100 | Đọc chữ PDF scan / ảnh bằng AI; `off` để tắt |
| `MAX_IMAGE_MB` | 10 | Dung lượng tối đa mỗi ảnh |
| `HOST`, `PORT` | `127.0.0.1`, `8000` | Địa chỉ server. Giữ `127.0.0.1` nếu chỉ dùng trên máy này |
| `DATA_DIR` | `data` ở gốc dự án | Nơi lưu `researchbook.db`, `uploads\`, `backups\` |
| `MAX_UPLOAD_MB` | 50 | Dung lượng tối đa mỗi file |
| `MAX_FILES_PER_UPLOAD` | 10 | Số file tối đa mỗi lần tải |
| `INGEST_WORKERS` | 2 | Số nguồn xử lý song song (máy yếu để 1) |
| `URL_TIMEOUT`, `URL_MAX_MB` | 20 giây, 15 MB | Giới hạn khi tải trang web |
| `URL_ALLOW_HOSTS` | (trống) | Máy chủ trong mạng nội bộ được phép làm nguồn web, cách nhau bằng dấu phẩy (`tên` hoặc `tên:cổng`). Mặc định chỉ nhận địa chỉ Internet công khai |
| `RETRIEVAL_TOP_K` | 8 | Số đoạn gửi cho AI ở chế độ "chỉ đoạn liên quan" |
| `FULL_CONTEXT_MAX_TOKENS` | 100000 | Ngưỡng để gửi toàn bộ nguồn; 0 = luôn chỉ gửi đoạn liên quan |
| `AI_TIMEOUT` | 300 giây | Thời gian chờ tối đa giữa hai lần nhận dữ liệu từ AI |
| `CHAT_HISTORY_TURNS` | 3 | Số lượt hỏi-đáp gần nhất gửi kèm |
| `ALLOWED_HOSTS` | trống | Tên máy được phép truy cập thêm (xem mục Bảo mật) |
| `MODELS_FILE` | `models.json` | Đổi file danh sách model |

Biến môi trường của Windows (nếu có) được ưu tiên hơn giá trị trong `.env`. Khi cập nhật lên bản mới, `start.bat` tự **thêm** các dòng cấu hình mới vào cuối `.env` (không sửa dòng bạn đã có).

### `backend\models.json`

Danh mục model của từng hãng (đã rà soát theo tài liệu chính thức ngày 17–18/11/2026): **tối đa 10 model mỗi hãng**, xếp theo mức nên dùng; model đầu tiên được tick sẵn khi chưa chọn gì. Tick các model hiện trong notebook và thêm model ngoài danh sách (**model tuỳ chỉnh**, tối đa 10 mỗi hãng) ở Cài đặt → AI & API key: tên model được kiểm tra với hãng trước khi lưu nên gõ sai sẽ bị báo ngay. App tự đọc lại file khi thay đổi. Mỗi model (phần sau `//` chỉ là chú thích ở đây, không ghi vào file thật vì JSON không cho phép chú thích):

```jsonc
{
  "provider": "gemini",              // gemini | openai | anthropic | deepseek | xai | openrouter | groq
  "model": "gemini-4-hydrogen",      // tên model của hãng (OpenRouter: "hãng/tên")
  "label": "Gemini 4 Hydrogen",      // tên hiển thị
  "context_window": 1048576,
  "max_output_tokens": 32000,
  "supports_reasoning": true,
  "reasoning_levels": ["low", "medium", "high"],
  "default_reasoning": "medium",
  "streaming": true,
  "price": { "input": 1.5, "output": 7.5 },
  "price_note": "ghi chú giá hiển thị trong bộ chọn",
  "cheap": false,                    // true = gợi ý cho Studio
  "vision": true                     // đọc được ảnh / PDF scan (dùng cho OCR)
}
```

- `default` / `studio_default` / `ocr_default` ở đầu file: model mặc định cho chat / Studio / đọc chữ. Để `null` thì app tự chọn (OCR chọn model vision rẻ nhất đọc được PDF).
- `options.max_request_tokens`: giới hạn token mỗi request của gói bạn dùng. Ghi sẵn 8000 cho Groq miễn phí; dùng gói Groq trả phí thì xoá dòng này để dùng đủ 131K.
- `options.groq_reasoning_format: "parsed"`: cho model Groq không phải gpt-oss (vd. Qwen) để thấy phần suy luận.
- `options.explicit_cache: true`: GPT-5.6 trở lên đánh dấu cache tường minh.
- `reasoning_map` (tuỳ chọn) đổi giá trị gửi cho hãng theo từng mức, ví dụ `{"high": "xhigh"}`.
- Trong form "Model tuỳ chỉnh" ở Cài đặt, "Xem model hiện có" lấy danh sách model mới nhất từ API của hãng; bấm một tên để điền sẵn.
- Sai cú pháp JSON thì app giữ danh sách cũ và ghi lỗi trong cửa sổ `start.bat`.

Cách mức suy luận được chuyển thành tham số của từng hãng:

| Hãng | Tức thì | Thấp / Vừa / Cao |
|---|---|---|
| OpenAI (Responses API) | `reasoning.effort: "none"` | `reasoning.effort: low/medium/high` |
| Anthropic | `thinking: {type: "disabled"}` (Sonnet 5.5: `between_tools`) | `thinking: {type: "adaptive"}` + `output_config.effort` |
| Gemini | `thinkingLevel: "minimal"` (Gemini 2.5: `thinkingBudget: 0`) | `thinkingLevel: low/medium/high` |
| DeepSeek | `thinking: {type: "disabled"}` | `reasoning_effort: low / high / max` |
| Groq | `reasoning_effort: "none"` (chỉ Qwen; gpt-oss không tắt được) | `reasoning_effort: low/medium/high` |
| xAI (Grok) | `reasoning_effort: "none"` (chỉ Grok 4.3) | `reasoning_effort: low/medium/high`; Grok 4.20 (không suy luận) không gửi tham số |
| OpenRouter | `reasoning: {effort: "none"}` | `reasoning: {effort: low/medium/high}` |

Model không cho tắt suy luận (Claude Opus 5.5 / Fable 5.2, GPT-6.2 Sol / Astra, Gemini 4.x, Gemini 3.8 Flash, Grok 4.7, GPT-OSS) không có mức "Tức thì". Model không hỗ trợ suy luận thì bộ chọn mức bị ẩn.

---

## 5. Bảo mật

ResearchBook là ứng dụng **một người dùng, chạy trên máy cá nhân**, không có đăng nhập. Các biện pháp đã có:

- **API key chỉ ở backend.** Key đọc từ `backend\.env` (trang Cài đặt ghi vào đúng file này); không API nào trả key về (chỉ 4 ký tự cuối), thông báo lỗi tự che key, `.env` không được phục vụ qua web. Trình duyệt chỉ nói chuyện với server cục bộ, server mới gọi hãng AI.
- **Chỉ nghe trên 127.0.0.1**: máy khác trong mạng không truy cập được (trừ khi bật **Mở từ điện thoại**, xem dưới).
- **Chống trang web lạ gọi vào app** (CSRF, DNS rebinding): server chỉ chấp nhận request có `Host` là `127.0.0.1` / `localhost` và từ chối request ghi dữ liệu đến từ trang web khác. Giới hạn 10 MB cho body JSON.
- **Kiểm tra file tải lên**: giới hạn dung lượng và số file; kiểm tra phần mở rộng **và** nội dung thật (file `.exe` đổi tên thành `.pdf` bị từ chối); tên file được làm sạch và file được lưu bằng mã ngẫu nhiên, nên tên kiểu `..\..\Windows\x.pdf` không thể ghi ra ngoài thư mục dữ liệu.
- **Chống path traversal** khi phục vụ giao diện và khi đọc/xoá file nguồn.
- **Trang web làm nguồn**: chỉ nhận địa chỉ Internet công khai (chặn localhost, 169.254.x, mạng LAN 192.168.x.x / 10.x / 172.16–31.x, CGNAT, IPv6 nội bộ) trừ máy chủ khai báo trong `URL_ALLOW_HOSTS`; localhost và 169.254.x luôn bị chặn. Kiểm tra lại cả từng lần chuyển hướng và IP thật khi kết nối (chống DNS rebinding); giới hạn thời gian và dung lượng tải.
- **Chống chèn lệnh từ tài liệu**: nội dung nguồn được bọc trong thẻ `<source>` và escape; AI được dặn coi nguồn là dữ liệu, không phải chỉ thị. Đây là giảm thiểu, không phải bảo đảm tuyệt đối.
- Header bảo mật: CSP chặn script lạ, không cho nhúng trong iframe, `nosniff`, `no-referrer`.
- **Mật khẩu notebook** (không bắt buộc): lưu dạng mã băm PBKDF2-SHA256 có muối (600.000 vòng), không lưu mật khẩu gốc. Nhập đúng thì máy chủ cấp một vé mở khoá ngẫu nhiên (chỉ nằm trong bộ nhớ máy chủ, hết hạn sau 12 giờ không dùng, mất khi tắt máy chủ). Một middleware chặn mọi API của notebook đang khoá khi thiếu vé (mã 423). Sai 5 lần liên tiếp thì phải chờ 30 giây. Đây là khoá truy cập, **không mã hoá** dữ liệu trên ổ đĩa.

**Mở từ điện thoại** (tắt sẵn, bật ở Cài đặt → Điện thoại) mở thêm một cổng riêng (mặc định 8443), máy tính vẫn dùng `http://127.0.0.1` như cũ:
- Chỉ HTTPS (chứng chỉ ECDSA tự tạo, lưu ở `data\remote\`, tự tạo lại khi đổi IP / sắp hết hạn) nên người cùng WiFi không đọc được mật khẩu hay nội dung.
- Chỉ nhận máy trong mạng nội bộ (10.x, 172.16–31.x, 192.168.x, link-local, IPv6 nội bộ); `Host` phải là IP nội bộ hoặc tên máy (chống DNS rebinding); không tin header `X-Forwarded-For`.
- Mọi `/api` cần đăng nhập; giao diện tải được để hiện màn hình nhập mật khẩu (không chứa dữ liệu). Request ghi dữ liệu phải có `Origin` đúng địa chỉ đó (chống CSRF).
- Mật khẩu băm **scrypt** có muối; đoán sai: khoá theo máy (5 lần → chờ 30 giây, gấp đôi mỗi lần, tối đa 15 phút) và khoá chung (30 lần sai trong 10 phút từ mọi máy → khoá 10 phút).
- Phiên: vé ngẫu nhiên 256 bit trong cookie `HttpOnly` + `Secure` + `SameSite=Strict`, hạn 30 ngày; database chỉ giữ mã băm SHA-256 của vé. Đổi mật khẩu / tắt tính năng / "Đăng xuất tất cả" huỷ mọi phiên.
- Từ điện thoại không làm được: API key, sao lưu toàn bộ, tệp báo lỗi, Bộ cài, cập nhật / tắt, ngân sách, cài đặt điện thoại; không có `/docs`, `/openapi.json`.

**Nếu muốn dùng từ máy khác trong mạng theo cách cũ** (không khuyến nghị, dùng **Mở từ điện thoại** thay thế): đặt `HOST=0.0.0.0` và `ALLOWED_HOSTS=<tên-máy-hoặc-IP>`. Khi đó **bất kỳ ai trong mạng đều dùng được app và tiêu tiền API của bạn**, vì không có đăng nhập. Tuyệt đối không mở cổng ra Internet.

**Lưu ý khi dùng script/curl**: request ghi dữ liệu không có header `Origin` (curl, Python) vẫn được chấp nhận; request có `Origin` khác app sẽ bị từ chối với mã 403.

---

## 6. Xử lý sự cố

| Hiện tượng | Cách xử lý |
|---|---|
| "Không tìm thấy Python" | Cài Python, tích "Add to PATH", mở cửa sổ cmd mới |
| "Không tìm thấy npm" ở lần đầu | Cài Node.js LTS, mở cửa sổ mới rồi chạy lại `start.bat` |
| `npm ci` / `pip install` lỗi mạng | Kiểm tra mạng/proxy rồi chạy lại; script tự làm tiếp |
| PowerShell báo `running scripts is disabled on this system` khi gõ `npm` / `rsbook` | Dùng **Command Prompt** (`cmd`) thay cho PowerShell; hoặc chạy một lần trong PowerShell: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| `'npm' is not recognized` / `'rsbook' is not recognized` | Đóng cửa sổ dòng lệnh rồi mở lại (sau khi cài Node.js hoặc cài ResearchBook, cửa sổ cũ chưa biết lệnh mới) |
| "Cổng 8000 đang được dùng" | ResearchBook đang chạy ở cửa sổ khác (mở http://127.0.0.1:8000), hoặc đổi `PORT` trong `.env` |
| Dưới ô chat báo chưa có model | Cài đặt (bánh răng) → AI & API key → dán key của một hãng |
| "API key không hợp lệ" / "Hết hạn mức" | Nhập lại key ở Cài đặt → AI & API key, kiểm tra số dư và giới hạn chi tiêu trên trang của hãng; hoặc bấm "Thử lại bằng model khác" |
| Thanh đỏ "Mất kết nối tới máy chủ" | Cửa sổ `start.bat` đã bị đóng hoặc máy vừa ngủ dậy. Chạy lại `start.bat`, trang tự kết nối lại |
| PDF scan / ảnh báo "cần AI đọc chữ" | Điền key Gemini, Claude hoặc OpenAI (model có `"vision": true`) rồi bấm "Xử lý lại" ở menu của nguồn. Hoặc chạy OCR bằng phần mềm khác rồi tải lại |
| "Đã vượt ngân sách API" | Cài đặt → Chi phí & sao lưu: tăng hạn mức, chuyển sang "Chỉ cảnh báo" hoặc tắt công tắc giới hạn |
| Groq báo "lớn hơn giới hạn token mỗi phút" | Gói miễn phí của Groq chỉ cho 8.000 token/phút. Tắt bớt nguồn, chọn "Chỉ đoạn liên quan", hoặc dùng hãng khác |
| Trang web báo lỗi 403 / không lấy được nội dung | Trang chặn công cụ tự động (vd. Wikipedia) hoặc cần JavaScript. Sao chép nội dung và dùng "Dán văn bản" |
| Giao diện cũ sau khi cập nhật | `start.bat --rebuild`, rồi `Ctrl+F5` trong trình duyệt |
| Điện thoại không mở được địa chỉ trong Cài đặt → Điện thoại | Điện thoại và máy tính phải cùng WiFi (không dùng 4G); cho phép python trong tường lửa Windows (mạng *Riêng tư*); WiFi công cộng / khách thường chặn các máy nhìn thấy nhau |
| Lỗi lạ, cần người khác xem giúp | Cài đặt → Giới thiệu → **Tạo tệp báo lỗi** (hoặc gõ `rsbook report`), gửi tệp .txt đó. Tệp không có tài liệu hay API key |
| Muốn xem tài liệu API | http://127.0.0.1:8000/docs |
| Gọi API bằng PowerShell bị lỗi font tiếng Việt | Gửi body dạng byte UTF-8: `-Body ([Text.Encoding]::UTF8.GetBytes($json)) -ContentType "application/json; charset=utf-8"` |

Nhật ký lỗi hiện trong cửa sổ `start.bat`. Khi báo lỗi, hãy chụp phần đó (đã tự che key).

---

## 7. Lỗi đã biết và giới hạn

**Chưa kiểm chứng với API thật**

- **DeepSeek, Groq, embedding (Gemini/OpenAI), đếm token chính xác, prompt caching và OCR** được viết theo tài liệu chính thức (11/2026). Chúng mới được kiểm thử bằng server giả lập, chưa gọi API thật. Nếu gặp lỗi lạ, chạy `backend\.venv\Scripts\python scripts\chat.py "câu hỏi" --model <id>` và gửi lại lỗi in ra.
- Tên model và giá trong `models.json` lấy theo thời điểm viết; hãng có thể đổi tên hoặc ngừng model. Lưu ý: giá Gemini 3.8 Flash **tăng gấp đôi từ 01/01/2027**, nhớ cập nhật `price`.
- Mới thử trên Chrome/Edge; chưa thử kỹ Firefox. Chưa thử trên máy rất yếu (RAM ≤ 4 GB) với nguồn rất lớn.

**Độ chính xác của chi phí**

- Không có API đếm token (DeepSeek, Groq) thì số token trước khi gửi chỉ là ước lượng theo số ký tự, có thể lệch ±20–30% với tiếng Việt. Số token sau khi trả lời là số hãng báo về.
- Ngân sách tính theo **giá ghi trong `models.json`**, không phải hoá đơn thật: chưa tính thuế, giảm giá giờ thấp điểm của DeepSeek, hay giá cache ghi theo thời hạn 1 giờ/12 giờ. Model chưa có giá thì không được tính vào ngân sách.
- Ngân sách được kiểm tra **trước** mỗi lượt gọi, nên lượt cuối cùng có thể vượt hạn mức một chút (một câu trả lời).
- Nếu dùng embedding qua API (Gemini/OpenAI), mỗi câu hỏi được nhúng một lần (rất rẻ, ~$0.000002) và được ghi vào nhật ký chi phí. Embedding chạy trên máy thì miễn phí, không ghi chi phí.

**Chức năng**

- OCR do AI làm nên có thể đọc sai chữ viết tay, bản scan mờ/nghiêng; nên đối chiếu chỗ quan trọng với bản gốc. PDF scan chỉ gửi được cho Gemini, Claude, GPT; DeepSeek/Groq chỉ đọc được ảnh.
- Tìm theo ý nghĩa mặc định chạy trên máy (miễn phí, không cần key). Lần đầu một sổ tay dùng một bộ đọc hiểu mới thì toàn bộ đoạn được mã hoá ở nền (bộ qua API tốn thêm một ít phí); đổi về bộ đã đọc trước đó thì không tốn gì. Khi cập nhật lên bản đổi cách mã hoá trên máy (như bản chia khúc 256 token), các đoạn được mã hoá lại ở nền.
- Không hỗ trợ `.doc`, `.ppt`, `.xls` cũ, ảnh `.heic`, audio/video, EPUB. PowerPoint/Excel chỉ đọc chữ, không đọc ảnh/biểu đồ/công thức.
- Trang web cần JavaScript để hiện nội dung, trang cần đăng nhập, hoặc trang chặn bot sẽ không lấy được.
- Câu trả lời không có trích dẫn hoặc trích dẫn chưa sát vẫn có thể xảy ra (do AI); app chỉ bảo đảm chip `[n]` trỏ đúng đoạn đã gửi.
- Khôi phục bản sao lưu toàn bộ phải làm bằng tay (giải nén vào `data`), không làm trong app để tránh ghi đè dữ liệu đang mở.
- Chưa có đăng nhập/nhiều người dùng; không đồng bộ giữa các máy.
- Không đổi được độ rộng các cột; chưa có tìm kiếm trong ghi chú, chưa kéo thả để đổi thứ tự nguồn; xoá là xoá hẳn, không có thùng rác.
- Gói JavaScript của giao diện khoảng 575 KB (chưa nén); mở lần đầu trên máy yếu có thể mất 1–2 giây.

**Đã sửa trong các đợt rà soát**: cho phép trang web khác gửi request ghi dữ liệu vào app; chấp nhận Host lạ (DNS rebinding); thiếu header bảo mật; launcher hiện sai cổng khi đặt `PORT` bằng biến môi trường; trang `/docs` bị CSP chặn.

---

## 8. Dành cho người phát triển

### Công nghệ

- **Backend**: FastAPI + uvicorn, SQLite (WAL, FTS5), gọi AI bằng `httpx` (không dùng SDK của hãng), stream bằng SSE. Thư viện: `pypdf`, `python-docx` (+ `lxml` cho PPTX/XLSX), `trafilatura`, `charset-normalizer`.
- **Frontend**: React 19 + Vite + TypeScript + Tailwind, React Query, `react-markdown` + `remark-gfm`, `markmap-view` (vẽ sơ đồ tư duy, MIT, chạy offline); hộp thoại, menu, thông báo đều tự viết.

### Cấu trúc

```
start.bat, dev.bat      khởi động từ mã nguồn (logic trong scripts/launcher.py)
bin/rsbook.js           lệnh rsbook của bản cài bằng npm (tải Python; uv chỉ tải khi cần cài thư viện rồi xoá;
                        menu, stop/status/update/uninstall)
bin/mcp.js              rsbook mcp: máy chủ MCP (stdio, không thư viện ngoài) gọi API của ResearchBook đang chạy:
                        tools (+ structuredContent), prompts, báo tiến độ, huỷ; rsbook mcp config in cấu hình dán sẵn;
                        biến RESEARCHBOOK_MCP_READONLY / _AUTOSTART / RESEARCHBOOK_URL
package.json            gói npm "researchbook" (scripts/prepack.js chạy trước khi đóng gói)
server.json             khai báo cho MCP Registry (prepack tự đồng bộ phiên bản với package.json)
scripts/chat.py         thử chat từ dòng lệnh
scripts/eval_*.py       đo chất lượng tìm đoạn (một notebook / nhiều loại tài liệu)
backend/
  .env.example          mẫu cấu hình
  models.json           danh sách model + giá
  app/
    main.py             FastAPI, xử lý lỗi tiếng Việt, phục vụ frontend/dist
    security.py         Host allowlist, chống CSRF, giới hạn body, header bảo mật
    config.py, db.py    cấu hình, SQLite + migration (migrations/001..008)
    routers/            notebooks, sources, folders (thư mục nguồn), retrieval, chat, notes, studio, backup
    ingest/             pdf, word, office (pptx/xlsx), text, url (chặn SSRF), ocr (AI đọc chữ)
    services/           chunker, ingestion (xử lý nền), vi_text, budget (nhật ký chi phí, ngân sách),
                        backup (sao lưu, tự sao lưu trước khi cập nhật, xuất/nhập notebook), whatsnew (Có gì mới,
                        hướng dẫn lần đầu), tokencal (hiệu chỉnh ước tính token theo hãng), uvtool, addons, cleanup,
                        remote + remote_server (mở từ điện thoại), report (tệp báo lỗi)
    changelog.py        nhật ký phiên bản cho mục Có gì mới
    remote_gate.py      cổng bảo vệ cho truy cập từ điện thoại (mạng nội bộ, Host, Origin, đăng nhập, quyền)
    retrieval/          retrieve(): FTS5 tiếng Việt + embedding (embedding.py), gửi toàn bộ / tìm kiếm, RRF,
                        đọc trọn chương / mục (focus.py), xếp hạng lại (rerank.py)
    providers/          gemini, openai, anthropic, openai_compat (deepseek, groq),
                        registry (models.json), reasoning, pricing
    chat/               prompts, citations, citation_check, followups, context (ước lượng), service (SSE)
    studio/             prompts (các tác vụ), service (chia phần rồi gộp), export (Markdown), audio (đọc giọng
                        Gemini TTS + nén MP3 cho Tóm tắt âm thanh)
  tests/                pytest + file mẫu trong fixtures/
frontend/src/
  api/                  client fetch, hooks React Query, SSE
  pages/                danh sách notebook, trang notebook, Chi phí & sao lưu
  components/           sources, chat, studio, ai (bộ chọn model), common
  lib/                  theme, models, cost
  i18n/vi.ts            chuỗi giao diện tiếng Việt
```

### Phát hành bản mới lên npm

Người dùng cài bằng `npm i -g researchbook` (lệnh `rsbook`, mã trong `bin/rsbook.js`). Gói npm chỉ gồm các mục trong `"files"` của `package.json`: mã backend, `scripts/launcher.py`, giao diện đã build (`frontend/dist`). Không bao giờ có `.env`, `data\`, `.venv` trong gói. Gói npm là **công khai**: ai cũng tải và đọc được mã trong gói.

1. Đổi phiên bản ở **hai** chỗ cho khớp: `backend/app/__init__.py` (`__version__ = "1.9"`) và `package.json` (`"version": "1.9.0"`). Thêm một mục cho bản mới ở **đầu** `backend/app/changelog.py` (câu ngắn viết cho người dùng): mục này hiện trong **Có gì mới** của người đã cập nhật.
2. Thử trên máy trước khi phát hành: ở thư mục gốc gõ `npm i -g .` rồi `rsbook`. Lệnh này tạo liên kết tới thư mục mã nguồn (chạy thẳng mã đang có, nhớ build giao diện trước), dữ liệu thử nằm ở `%USERPROFILE%\.researchbook`. Thử xong gõ `rsbook uninstall`: xoá dữ liệu thử và liên kết, thư mục mã nguồn giữ nguyên. Muốn thử đúng y gói sẽ phát hành thì dùng `npm pack` rồi `npm i -g .\researchbook-1.9.0.tgz`.
3. Phát hành: `npm login` (một lần), rồi `npm publish` ở thư mục gốc. Gói mô hình **Đa ngôn ngữ** là gói npm riêng `researchbook-e5-multi` (thư mục `packages/researchbook-e5-multi`, bản gốc không sửa, ~82 MB nén): chuẩn bị bằng `backend\.venv\Scripts\python scripts\pack_multi_model.py backend\.models\multilingual-e5-small` rồi `npm publish` trong thư mục gói; npm lỗi thì app tự tải từ Hugging Face. Gói mô hình **Cơ bản** (Việt–Anh–Pháp) là gói npm riêng `researchbook-e5-vien` (thư mục `packages/researchbook-e5-vien`); chỉ cần phát hành lại khi đổi mô hình: chạy `uv run --no-project --with onnx --with numpy python scripts/prune_vocab.py backend/.models/multilingual-e5-small packages/researchbook-e5-vien`, đổi `NPM_VERSION` và mã SHA-256 trong `backend/app/retrieval/local_embed.py` theo `manifest.json` (thêm một mục `Legacy` ghi kích thước tệp của bản cũ để máy đã cài bản cũ tự lên bản mới), rồi `npm publish` trong thư mục gói **trước** khi phát hành ResearchBook dùng bản đó. Trước khi đóng gói, `scripts/prepack.js` tự kiểm tra hai phiên bản khớp, build lại giao diện và dọn `__pycache__`.
4. Máy người dùng hỏi npm ~6 giờ một lần (hoặc ngay khi rê chuột vào số phiên bản ở góc dưới trái): thấy bản mới thì hiện nút **Cập nhật bản mới**; bấm là `rsbook` tự cài bản mới bằng npm rồi chạy lại. Dữ liệu ở `~/.researchbook` không bị đụng tới; migration database tự chạy khi khởi động.
5. MCP Registry (sau khi `npm publish`, để trợ lý AI tìm thấy ResearchBook): `prepack` đã đổi phiên bản trong `server.json` cho khớp (commit tệp này). Cài [`mcp-publisher`](https://github.com/modelcontextprotocol/registry), chạy `mcp-publisher login github` (tài khoản là thành viên tổ chức researchbook-team, vì tên là `io.github.researchbook-team/researchbook`, khớp `mcpName` trong `package.json`) rồi `mcp-publisher publish` ở thư mục gốc.
6. GitHub Release + GitHub Packages: đẩy tag `vX.Y.Z`, rồi tạo Release cho tag đó (`gh release create vX.Y.Z --title "v X.Y.Z" --notes-file …`). Workflow `.github/workflows/publish-packages.yml` tự chạy: build container (`Dockerfile`), chạy thử (khởi động, `/api/health`, chặn `Host` lạ, dữ liệu còn sau khi khởi động lại, chạy bằng user thường) rồi đẩy `ghcr.io/researchbook-team/researchbook` với tag `X.Y.Z`, `X.Y`, `latest` cho `linux/amd64` và `linux/arm64`. Chạy lại tay được ở tab Actions (*Run workflow*). Gói npm chỉ phát hành trên npmjs.com (`npm publish`), không phát hành lên GitHub Packages.

Thử cài thật trên Linux, Mac (chip Apple) và Windows: workflow `.github/workflows/install-test.yml` (tab **Actions** trên GitHub → *Run workflow*, hoặc tự chạy khi đẩy tag `v*`): đóng gói, `npm i -g`, chạy `rsbook`, cài Bộ đọc hiểu Cơ bản, `rsbook report`, tắt.

Thử luồng cập nhật mà không phát hành thật: đặt `RESEARCHBOOK_REGISTRY` (registry trả `{"version": ...}` ở `/researchbook/latest`) và `RESEARCHBOOK_UPDATE_SPEC` (đường dẫn tệp `.tgz` bản mới).

### Kiểm thử

```bat
cd backend
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest -q
```

```bat
cd frontend
npm run typecheck
npm test
```

`npm test` chạy thẳng TypeScript nên cần Node.js 22.6+.

Máy chủ MCP và lệnh `rsbook` (Node, không cần Python; backend giả, không gọi mạng):

```bat
node scripts\test_mcp.js
node scripts\test_cli.js
```

Workflow `.github/workflows/ci.yml` chạy tất cả (build và kiểm thử giao diện, `npm audit`, bản dịch, pytest, hai tệp trên) cho mỗi PR và mỗi lần đẩy lên `main`; Actions được ghim theo mã commit.

Test dùng provider giả, không gọi API thật và không tốn tiền. Muốn tạo lại file PDF mẫu: `.venv\Scripts\python tests\make_fixtures.py`.

Đo chất lượng tìm đoạn (chạy trên bản sao / thư mục tạm, không ghi vào dữ liệu thật; key chỉ đọc từ `backend\.env`):

```bat
:: một notebook có sẵn: câu tự sinh từ tài liệu (miễn phí), so các cách trộn / rerank
backend\.venv\Scripts\python scripts\eval_retrieval.py --notebook "tên notebook"
:: nhiều loại tài liệu (giáo trình, luật, báo cáo, truyện, tiếng Anh...): AI rẻ viết câu hỏi diễn đạt lại
:: (~$0.006 cho 45 đoạn, lưu lại để chạy lại không tốn thêm), đo đúng đường tìm của app so với chỉ tìm từ khoá
backend\.venv\Scripts\python scripts\eval_suite.py --suite scripts\eval_suite.json --work D:\rb-eval ^
    --db-notebook "tên notebook=Truyện"
```

Bộ tài liệu khai báo trong `scripts/eval_suite.json` (file hoặc URL cho mỗi loại; mẫu có sẵn một sách tiếng Anh phạm vi công cộng). Đo lần đầu (3 bộ, 190 câu hỏi): câu dán nguyên văn từ tài liệu đứng đầu 60–67% → sửa xong 100%; câu diễn đạt lại / gõ vội còn yếu với truyện dài (đúng trong 10 kết quả đầu 33–47%) - hướng cải thiện tiếp theo.

Thử chat từ dòng lệnh (gọi API thật, **có tốn phí**):

```bat
backend\.venv\Scripts\python scripts\chat.py --models
backend\.venv\Scripts\python scripts\chat.py "Câu hỏi của bạn" --model gemini-3.5-flash-lite --reasoning low
```

### API chính

Tài liệu đầy đủ, thử trực tiếp: http://127.0.0.1:8000/docs

| Method | Path | Mô tả |
|---|---|---|
| GET | `/api/health` | Trạng thái server, phiên bản schema |
| GET/POST | `/api/notebooks` | Danh sách / tạo notebook |
| GET/PATCH/DELETE | `/api/notebooks/{id}` | Xem / sửa (tên, biểu tượng, mô tả) / xoá (kèm toàn bộ dữ liệu) |
| POST | `/api/notebooks/{id}/unlock` \| `/lock` | Mở khoá bằng mật khẩu (trả vé, gửi lại trong header `X-Notebook-Key`) / khoá lại |
| PUT | `/api/notebooks/{id}/password` | Đặt / đổi / gỡ mật khẩu (`current_password`, `new_password`) |
| GET | `/api/notebooks/{id}/sources` | Danh sách nguồn |
| POST | `/api/notebooks/{id}/sources/upload` \| `/text` \| `/url` | Thêm nguồn |
| PATCH | `/api/notebooks/{id}/sources/enabled` | Bật/tắt hàng loạt |
| GET/PATCH/DELETE | `/api/sources/{id}` | Nguồn; `/content` toàn văn; `/reprocess` xử lý lại |
| GET | `/api/chunks/{id}` | Một đoạn (dùng cho trích dẫn) |
| POST | `/api/notebooks/{id}/retrieve` | Xem chat sẽ gửi đoạn nào cho AI |
| GET | `/api/models` | Model dùng được (kèm giá), hãng thiếu key |
| GET | `/api/models/remote/{provider}` | Danh sách model từ API của hãng |
| GET/PATCH | `/api/notebooks/{id}/ai-settings` | Model, mức suy luận mặc định |
| POST | `/api/notebooks/{id}/context-estimate` | Ước lượng token và chi phí trước khi gửi |
| POST | `/api/notebooks/{id}/chat` | SSE: `start` → `thinking`* → `token`* → `citations` → `suggestions` → `usage` (kèm `cost_usd`) → `done`/`error` |
| GET/DELETE | `/api/notebooks/{id}/messages` | Lịch sử chat / xoá |
| GET | `/api/studio/tasks` | Danh sách tác vụ Studio |
| POST | `/api/notebooks/{id}/studio/{task}` | SSE: `start` → `progress`* → `token`* → `citations` → `usage` → `done`/`error`. Body: `model`, `topic` (chủ đề, bắt buộc với `mindmap`), `count` (5-50, `quiz`) |
| GET/POST | `/api/notebooks/{id}/notes` | Ghi chú |
| GET/PATCH/DELETE | `/api/notes/{id}` | Ghi chú; `/export.md` tải Markdown |
| POST | `/api/messages/{id}/save-as-note` | Lưu câu trả lời thành ghi chú |
| GET | `/api/usage?days=30`, `/api/budget` | Thống kê chi phí; trạng thái ngân sách |
| GET/POST | `/api/backups` | Danh sách / tạo bản sao lưu; `GET /api/backups/{name}` tải về |
| GET | `/api/notebooks/{id}/export.zip` | Xuất notebook |
| POST | `/api/notebooks/import` | Nhập notebook (multipart, trường `file`) |

> `requirements*.txt` chỉ được chứa ký tự ASCII: pip trên Windows đọc file bằng bảng mã hệ thống, chữ có dấu sẽ làm hỏng cài đặt.
