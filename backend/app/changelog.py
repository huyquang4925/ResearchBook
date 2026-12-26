"""Nhật ký phiên bản cho mục "Có gì mới" (biểu tượng chuông ở trang danh sách notebook).

Mỗi bản phát hành thêm MỘT mục ở ĐẦU danh sách: version đúng như backend/app/__init__.py, title ngắn, items là
các câu ngắn viết cho người dùng (không nhắc tên file, lệnh hay cấu hình). Chỉ hiện các bản <= bản đang chạy.
title và từng item bọc N_() (services/whatsnew.py dịch lúc trả về); thêm bản dịch en/fr/zh/es/de (docs/i18n.md).
"""

from __future__ import annotations

from .i18n import N_

RELEASES: list[dict] = [
    {
        "version": "1.9.14",
        "title": N_("Dùng ResearchBook ngay trong Claude, Codex, Gemini"),
        "items": [
            N_("Sửa lỗi nhấn phím cách khi đổi tên thư mục nguồn làm thư mục đóng hoặc mở."),
            N_("Ghi chú Studio giữ đúng định dạng và trích dẫn khi AI bọc toàn bộ kết quả trong khối Markdown."),
            N_("Sửa lỗi kéo đổi độ rộng cột bị kẹt khi thao tác bị gián đoạn."),
            N_("Cài đặt có tab MCP mới: chọn ứng dụng AI bạn dùng, làm theo từng bước có hình minh hoạ, bấm là sao chép lệnh. Nối xong, trợ lý tìm trong các notebook của bạn và trả lời kèm tên tài liệu, số trang."),
            N_("Bộ cài có thêm Logo theo dịp lễ: logo đổi theo ngày lễ của nơi bạn sống, tắt được bất cứ lúc nào."),
            N_("Mở ResearchBook từ cửa sổ lệnh không còn tự bật trình duyệt: chọn “Mở ResearchBook trên trình duyệt” rồi nhấn Enter. Trong menu có thêm mục cập nhật lên bản mới."),
            N_("Chữ phụ (ngày tháng, gợi ý, ghi chú nhỏ) và chữ trên nút chính rõ hơn, dễ đọc hơn ở cả giao diện sáng và tối."),
            N_("Sửa một số lỗi khi trò chuyện, thêm nguồn và tìm kiếm."),
        ],
    },
    {
        "version": "1.9.13",
        "title": N_("Tự nhận ngôn ngữ của máy và trình duyệt"),
        "items": [
            N_("Lần đầu mở, giao diện web theo ngôn ngữ của trình duyệt, cửa sổ lệnh theo ngôn ngữ của máy; ngôn ngữ chưa hỗ trợ thì dùng tiếng Anh."),
            N_("Nếu giao diện chuyển sang tiếng Anh sau khi cập nhật, hãy bấm nút cờ ở thanh trên cùng để chọn lại ngôn ngữ một lần; lựa chọn sẽ được ghi nhớ."),
        ],
    },
    {
        "version": "1.9.12",
        "title": N_("Slide chuyên nghiệp với giao diện tuỳ chọn, báo cáo theo độ dài"),
        "items": [
            N_("Bản trình bày được thiết kế lại: mỗi slide tự chọn bố cục hợp với nội dung (ý chính, thẻ so sánh, con số "
               "nổi bật, các bước, thông điệp, trang chuyển phần) và xem trước ngay trong ghi chú giống hệt tệp "
               "PowerPoint."),
            N_("Chọn giao diện slide: 4 theme có sẵn, hoặc Tuỳ chỉnh - mô tả màu sắc, phong cách, người "
               "xem để AI thiết kế theo. Đổi giao diện được cả sau khi đã tạo; mở bản trình bày bằng Google Slides hoặc Canva để sửa tiếp: ResearchBook tải tệp PowerPoint về và mở sẵn "
               "trang của dịch vụ, kèm hướng dẫn tải lên."),
            N_("Báo cáo có ba độ dài: Ngắn hơn, Mặc định, Dài hơn."),
            N_("Tìm ghi chú trong Studio theo tiêu đề và nội dung, gõ không dấu vẫn tìm được."),
            N_("Thêm nhà cung cấp AI Cohere, Cerebras, NVIDIA và Together AI."),
        ],
    },
    {
        "version": "1.9.11",
        "title": N_("Báo cáo, bản trình bày PowerPoint và bộ đọc hiểu cài riêng"),
        "items": [
            N_("Studio có thêm Báo cáo (báo cáo chi tiết có tiêu đề và bố cục theo yêu cầu của bạn) và Bản trình bày "
               "(tạo slide theo yêu cầu, tải về file PowerPoint .pptx)."),
            N_("Mọi tác vụ Studio hỏi yêu cầu trước khi tạo, và cho chọn riêng các nguồn AI cần đọc cho lần tạo đó "
               "(cột Nguồn không đổi)."),
            N_("Tải ghi chú về dạng .md, .txt hoặc .docx. Studio bỏ Mục lục chủ đề và Dòng thời gian (ghi chú cũ vẫn mở "
               "được)."),
            N_("Bộ cài có ba bộ đọc hiểu chạy trên máy riêng biệt (E5 Small, BGE-M3, Granite 97M) và bộ xếp hạng lại: "
               "chỉ tải khi bạn bấm cài, gỡ được từng bộ. Mô hình bản trước tự tải về mà không sổ tay nào dùng được dọn "
               "đi để lấy lại dung lượng."),
            N_("Thêm font chữ Times New Roman và Arial."),
            N_("Trợ lý AI qua MCP sửa / xoá an toàn hơn (xem trước rồi mới xác nhận), chạy việc dài trong nền, tiếp tục "
               "cuộc trò chuyện và hỏi trên mọi notebook; thêm lệnh rsbook mcp install."),
            N_("Nhận ra câu hỏi tiếng Đức ngắn tốt hơn; sửa một số lỗi."),
        ],
    },
    {
        "version": "1.9.10",
        "title": N_("Tiếng Đức, nhiều cuộc trò chuyện, mẫu prompt và nguồn YouTube"),
        "items": [
            N_("Thêm tiếng Đức (Deutsch) cho giao diện, câu trả lời và cửa sổ lệnh: trò chuyện, câu hỏi gợi ý, Studio, "
               "tóm tắt âm thanh và tìm theo từ khoá trong tài liệu tiếng Đức, kể cả hỏi theo chương (\"Kapitel 3\")."),
            N_("Thêm nguồn sách EPUB, trang HTML đã lưu về máy và tài liệu OpenDocument của LibreOffice (.odt, .ods, "
               ".odp)."),
            N_("Thêm nguồn từ link YouTube (lấy phụ đề kèm mốc thời gian) và tệp âm thanh / video (Gemini chép lời). "
               "Thêm trùng tệp hoặc link thì được hỏi lại."),
            N_("Mỗi notebook có nhiều cuộc trò chuyện riêng; câu trả lời và ghi chú vẽ được sơ đồ."),
            N_("Studio có mẫu prompt: dùng mẫu có sẵn hoặc tự viết, chạy trên một nguồn, hoặc tự chạy mỗi khi thêm "
               "nguồn mới."),
            N_("Tìm trong nội dung mọi notebook và Hỏi AI trên mọi notebook, câu trả lời có trích dẫn."),
            N_("Thêm bộ đọc hiểu chạy trên máy BGE-M3 (tốt nhất) và Granite 97M (nhẹ), cùng bộ xếp hạng lại chạy trên "
               "máy."),
            N_("Thêm mục Liên hệ ở Cài đặt → Giới thiệu: website, email, Discord, GitHub và npm."),
        ],
    },
    {
        "version": "1.9.9",
        "title": N_("Sắp xếp nguồn theo ngôn ngữ giao diện"),
        "items": [
            N_("Sắp xếp nguồn theo tên hoặc theo loại giờ theo đúng ngôn ngữ giao diện đang dùng, và áp dụng cả cho nguồn "
               "trong từng thư mục."),
            N_("Chạy ResearchBook từ mã nguồn trên macOS và Linux dễ như trên Windows."),
            N_("Sửa một số lỗi và tối ưu hóa trải nghiệm người dùng."),
        ],
    },
    {
        "version": "1.9.8",
        "title": N_("Trả lời bằng tiếng Trung và tiếng Tây Ban Nha"),
        "items": [
            N_("Ngôn ngữ trả lời có thêm tiếng Trung và tiếng Tây Ban Nha: trò chuyện, câu hỏi gợi ý, Studio và tóm tắt "
               "âm thanh đều dùng được cả 5 ngôn ngữ. Chế độ Mặc định trả lời theo ngôn ngữ của câu hỏi."),
            N_("Tìm theo từ khoá trong tài liệu tiếng Trung và tiếng Tây Ban Nha chính xác hơn, kể cả hỏi theo chương / "
               "phần."),
            N_("Sửa một số lỗi và tối ưu hóa trải nghiệm người dùng."),
        ],
    },
    {
        "version": "1.9.7",
        "title": N_("Bảo mật tốt hơn cho API key, trợ lý AI và sao lưu"),
        "items": [
            N_("API key đã lưu cho cổng API tuỳ chỉnh chỉ được gửi tới đúng địa chỉ đã lưu. Đổi địa chỉ thì cần nhập lại "
               "key."),
            N_("Trợ lý AI tìm kiếm trong sổ tay hoàn toàn trên máy, không gửi câu hỏi cho hãng AI, và chỉ lấy tệp trong các "
               "thư mục quen thuộc như Tài liệu, Tải về, Màn hình."),
            N_("Trang web làm nguồn: mặc định chỉ nhận trang trên Internet. Trang trong mạng nội bộ cần được cho phép trong "
               "cấu hình."),
            N_("Bản sao lưu không còn mang theo phiên đăng nhập của điện thoại; tạo nhiều bản sao lưu cùng lúc không còn "
               "bị lỗi."),
            N_("Sửa một số lỗi và tối ưu hóa trải nghiệm người dùng."),
        ],
    },
    {
        "version": "1.9.6",
        "title": N_("Nối ResearchBook với trợ lý AI qua MCP"),
        "items": [
            N_("Trợ lý AI như Claude, Codex, Antigravity, Cursor, Gemini CLI tìm, đọc và trích dẫn tài liệu trong sổ tay "
               "của bạn (MCP). Gõ rsbook mcp config để lấy cấu hình dán sẵn cho từng ứng dụng."),
            N_("Trợ lý AI còn tạo được notebook, thêm nguồn, hỏi đáp và chạy Studio giúp bạn. Notebook có mật khẩu không "
               "mở được qua trợ lý AI."),
            N_("Sửa một số lỗi và tối ưu hóa trải nghiệm người dùng."),
        ],
    },
    {
        "version": "1.9.5",
        "title": N_("Giao diện 5 ngôn ngữ, trả lời bằng tiếng Anh và tiếng Pháp"),
        "items": [
            N_("Giao diện có 5 ngôn ngữ: Tiếng Việt, English, Français, 简体中文, Español. Đổi bằng nút cờ ở thanh trên "
               "cùng; thông báo và cửa sổ lệnh rsbook cũng đổi theo."),
            N_("Ngôn ngữ trả lời cho từng notebook (nút Tuỳ chỉnh): Mặc định trả lời theo ngôn ngữ của câu hỏi (Việt, Anh "
               "hoặc Pháp), hoặc luôn trả lời bằng tiếng Việt, tiếng Anh hay tiếng Pháp. Áp dụng cho trò chuyện, câu hỏi "
               "gợi ý và Studio."),
            N_("Hỏi bằng ngôn ngữ khác với tài liệu (vd. hỏi tiếng Pháp về tài liệu tiếng Việt): AI tự dịch câu hỏi để "
               "tìm đúng đoạn, rồi trả lời bằng ngôn ngữ bạn chọn."),
            N_("Tìm theo từ khoá tiếng Anh và tiếng Pháp tốt ngang tiếng Việt: gõ thiếu dấu, số ít / số nhiều, gõ sai "
               "chính tả, viết tắt, hỏi theo chương / phần bằng chữ (chapitre deux, third part, 3e partie)."),
            N_("Bộ đọc hiểu chạy trên máy · Cơ bản (trước đây là Việt–Anh) nay đọc được cả tài liệu tiếng Pháp, chính "
               "xác như bản đầy đủ. Máy đã cài bản cũ tự cập nhật."),
            N_("Sửa một số lỗi và tối ưu hóa trải nghiệm người dùng."),
        ],
    },
    {
        "version": "1.9.4",
        "title": N_("Thêm Mistral, Perplexity, Command Code, Microsoft AI; logo màu"),
        "items": [
            N_("Thêm Mistral AI: Mistral 5 Flash và Nano, Mistral Large 4, Mistral Small 4."),
            N_("Thêm Perplexity: một key gọi được model của nhiều hãng."),
            N_("Thêm Command Code: một key gọi được model của nhiều hãng với giá gốc của hãng. Cần gói có API của Command Code hoặc nạp tín dụng."),
            N_("Thêm Microsoft AI (MAI): MAI-Code-2-Flash và MAI-Thinking-1."),
            N_("Sửa một số lỗi và tối ưu hóa trải nghiệm người dùng."),
        ],
    },
    {
        "version": "1.9.3",
        "title": N_("Quản lý lưu trữ, dọn dẹp, nén dữ liệu"),
        "items": [
            N_("Cài đặt → Lưu trữ: xem ResearchBook chiếm bao nhiêu trên máy, chia theo tài liệu gốc, nội dung, dữ liệu đọc "
               "hiểu, mô hình AI, bản sao lưu. Bấm Phân tích dung lượng để xem chi tiết theo từng notebook."),
            N_("Nút Dọn dẹp: xoá tệp tạm và nén dữ liệu sổ tay. Với dữ liệu mẫu, phần dữ liệu sổ tay nhỏ đi "
               "khoảng một phần ba."),
            N_("Bỏ file gốc (PDF, Word, ảnh) của nguồn đã xử lý xong để tiết kiệm chỗ: nội dung, trích dẫn và số trang vẫn giữ "
               "nguyên, Xử lý lại vẫn dùng được. Làm từng nguồn (menu ⋮), cả notebook, hoặc bật tự động."),
            N_("Nén dữ liệu đọc hiểu (tuỳ chọn): phần này chỉ còn một nửa dung lượng, kết quả tìm gần như không đổi; tắt đi là "
               "về như cũ."),
        ],
    },
    {
        "version": "1.9.2",
        "title": N_("Ghim notebook, thư mục nguồn, thẻ ghi nhớ, tóm tắt âm thanh"),
        "items": [
            N_("Ghim notebook hay dùng lên đầu danh sách (biểu tượng ghim trên thẻ hoặc menu ⋮)."),
            N_("Thư mục cho nguồn: tạo thư mục, kéo thả nguồn vào, tick một thư mục để bật / tắt cả thư mục; một nguồn "
               "có thể nằm ở nhiều thư mục. Chuyển qua lại giữa xem theo thư mục và xem danh sách; có ô tìm và sắp xếp."),
            N_("Studio → Thẻ ghi nhớ: 5-50 thẻ hỏi - đáp theo yêu cầu, lật thẻ để học."),
            N_("Studio → Tóm tắt âm thanh: nghe nội dung nguồn như podcast (2 người trò chuyện hoặc 1 người đọc), dài "
               "2, 5 hoặc 10 phút, tệp MP3 tải về được. Cần API key Google Gemini."),
            N_("Phím tắt: N tạo notebook, A thêm nguồn, C tới ô hỏi, / tìm, [ ] ẩn / hiện cột, ? xem tất cả."),
            N_("Kéo tệp thả vào bất kỳ đâu trong notebook để thêm nguồn."),
        ],
    },
    {
        "version": "1.9.1",
        "title": N_("Mở từ điện thoại, tệp báo lỗi, chạy trên Mac và Linux"),
        "items": [
            N_("Mở ResearchBook từ điện thoại, máy tính bảng trong cùng WiFi: bật ở Cài đặt → Điện thoại, quét mã QR, nhập "
               "mật khẩu. Kết nối được mã hoá; trên điện thoại không xem được API key hay bản sao lưu."),
            N_("Nút Tạo tệp báo lỗi (Cài đặt → Giới thiệu) và lệnh rsbook report: gom phiên bản và nhật ký, tự xoá API "
               "key, để gửi cho người hỗ trợ."),
            N_("Cài và chạy được trên máy Mac và Linux."),
        ],
    },
    {
        "version": "1.9",
        "title": N_("Hướng dẫn lần đầu, tự sao lưu, tiết kiệm token"),
        "items": [
            N_("Lần đầu mở ResearchBook có hướng dẫn từng bước: nhập API key, chọn model, cài bộ đọc hiểu trên máy."),
            N_("Tự sao lưu dữ liệu ngay trước khi chạy bản mới. Bản sao nằm ở Cài đặt → Chi phí & sao lưu."),
            N_("Tiết kiệm token: bản đồ chương / mục và lịch sử trò chuyện dài được hãng AI lưu đệm, các câu hỏi sau rẻ hơn."),
            N_("Trích dẫn liền nhau gộp gọn thành một ô (ví dụ 67–99), bấm để xem từng đoạn; không còn nhầm với khoảng số "
               "như [18, 60]."),
            N_("Dán nguyên một câu trong tài liệu để hỏi: đoạn chứa đúng câu đó luôn được tìm thấy đầu tiên."),
            N_("Ước tính chi phí sát hơn: app học dần từ số token thật mà từng hãng tính."),
            N_("Bản cài nhẹ hơn."),
        ],
    },
    {
        "version": "1.8.6",
        "title": N_("Hai bộ đọc hiểu trên máy"),
        "items": [
            N_("Bộ đọc hiểu trên máy có hai lựa chọn ở Cài đặt → Bộ cài: Việt – Anh (nhẹ) và Đa ngôn ngữ."),
            N_("App gợi ý bộ hợp với tài liệu của bạn, ví dụ có nguồn tiếng Nhật, tiếng Trung thì nên dùng Đa ngôn ngữ."),
            N_("Chuyển qua lại giữa hai bộ không phải đọc lại tài liệu tiếng Việt và tiếng Anh."),
        ],
    },
    {
        "version": "1.8.5",
        "title": N_("Bám sát tài liệu, chọn nhiều model"),
        "items": [
            N_("AI từ chối ngắn gọn câu hỏi không liên quan tới tài liệu của notebook."),
            N_("Mỗi hãng tick được nhiều model; mọi model đã tick đều hiện trong ô chọn model khi chat."),
            N_("Bản cài gọn hơn nhiều; sau khi cập nhật, app tự dọn file thừa của bản cũ."),
        ],
    },
    {
        "version": "1.8.2",
        "title": N_("Sửa lỗi và tối ưu trải nghiệm người dùng"),
        "items": [
            N_("Sửa một số lỗi và tối ưu hóa trải nghiệm người dùng."),
        ],
    },
    {
        "version": "1.8.1",
        "title": N_("Gỡ cài đặt sạch hơn"),
        "items": [
            N_("Python riêng của ResearchBook không ghi gì ra ngoài thư mục dữ liệu; gỡ cài đặt dọn sạch."),
            N_("Sửa một số lỗi và tối ưu hóa trải nghiệm người dùng."),
        ],
    },
    {
        "version": "1.8",
        "title": N_("Tìm đoạn chính xác hơn, cài bằng một lệnh"),
        "items": [
            N_("Cài bằng npm và mở bằng một lệnh rsbook; có thông báo và nút cập nhật khi có bản mới."),
            N_("Tab Cài đặt → Bộ cài: tải thêm thành phần khi cần, giữ bản cài gốc nhẹ."),
            N_("Tìm đoạn liên quan chính xác hơn: hiểu tên nguồn, chương, mục; gom đoạn theo chương khi gửi cho AI."),
            N_("Tuỳ chọn xếp hạng lại kết quả tìm (rerank) cho tài liệu dài, ở Cài đặt → Đọc hiểu nguồn."),
        ],
    },
    {
        "version": "1.7.5",
        "title": N_("Tuỳ chỉnh chat, giao diện gọn hơn"),
        "items": [
            N_("Độ dài câu trả lời có thêm mức Linh hoạt: AI tự viết ngắn hay dài theo từng câu hỏi."),
            N_("Chỉ dẫn Tuỳ chỉnh (vai trò, xưng hô, giọng văn) được giữ ở mọi câu trả lời."),
        ],
    },
    {
        "version": "1.7",
        "title": N_("Chọn bộ đọc hiểu cho từng notebook"),
        "items": [
            N_("Mỗi notebook tự chọn bộ đọc hiểu: chạy trên máy (miễn phí) hoặc của Gemini, OpenAI, OpenRouter, "
               "Voyage AI, Cohere, Jina AI."),
            N_("Đổi qua lại giữa các bộ không phải đọc lại; app báo trước chi phí khi chọn bộ trả phí."),
            N_("Bộ đọc theo ngữ cảnh hiểu mỗi đoạn thuộc chương nào, hợp với sách nhiều chương."),
        ],
    },
]
