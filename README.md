::: {align="center"}
# VidSub AI Pro

### Công cụ tạo phụ đề, dịch thuật và lồng tiếng video tự động bằng AI

![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Whisper](https://img.shields.io/badge/Whisper-Speech%20Recognition-6741D9?style=for-the-badge)
![FFmpeg](https://img.shields.io/badge/FFmpeg-007808?style=for-the-badge&logo=ffmpeg&logoColor=white)
:::

------------------------------------------------------------------------

## 1. Giới thiệu

**VidSub AI Pro** là phần mềm hỗ trợ tự động hóa quy trình tạo phụ đề,
dịch nội dung và lồng tiếng cho video bằng trí tuệ nhân tạo (AI).

Phần mềm cho phép người dùng lấy video từ Douyin, YouTube, TikTok hoặc
tải video trực tiếp từ máy tính. Sau đó, hệ thống nhận diện lời thoại,
tạo phụ đề có mốc thời gian, dịch nội dung sang tiếng Việt, tạo giọng
đọc AI và ghép thành video hoàn chỉnh.

Ứng dụng chạy trên máy tính Windows và cung cấp giao diện sử dụng thông
qua trình duyệt web tại địa chỉ nội bộ `http://127.0.0.1:8000`.

## 2. Giao diện phần mềm

### 2.1. Màn hình nhập video và cấu hình dịch

Người dùng có thể dán liên kết video hoặc chọn video từ máy tính, lựa
chọn cấu hình nhận diện và nhà cung cấp AI dịch thuật.

![Màn hình nhập video](docs/images/01-man-hinh-nhap-video.png)

### 2.2. Màn hình biên tập và chỉnh sửa bản dịch

Sau khi nhận diện và dịch, người dùng có thể xem video, kiểm tra nội
dung từng câu phụ đề và chỉnh sửa bản dịch trực tiếp trước khi xuất
video.

![Màn hình biên tập và lồng
tiếng](docs/images/02-man-hinh-bien-tap-long-tieng.png)

### 2.3. Cấu hình âm thanh và phụ đề

Người dùng có thể chọn giọng đọc, điều chỉnh tốc độ đọc, âm lượng nhạc
nền, bật/tắt lồng tiếng AI, bật/tắt phụ đề và tùy chỉnh vị trí hiển thị
phụ đề.

![Cấu hình âm thanh và phụ
đề](docs/images/03-cau-hinh-am-thanh-phu-de.png)

### 2.4. Kết quả xuất video

Sau khi xử lý hoàn tất, người dùng có thể xem trước và tải video MP4 đã
hoàn thiện hoặc tải riêng tệp phụ đề định dạng SRT.

![Kết quả xuất video](docs/images/04-xuat-video-thanh-cong.png)

## 3. Chức năng chính

### 3.1. Nhập video từ nhiều nguồn

-   Dán liên kết video từ Douyin, YouTube và TikTok.
-   Tải video trực tiếp từ máy tính.
-   Tự động chuẩn bị dữ liệu âm thanh phục vụ nhận diện lời thoại.

### 3.2. Nhận diện giọng nói và tạo phụ đề

-   Sử dụng Whisper để nhận diện lời nói trong video.
-   Tạo nội dung lời thoại kèm mốc thời gian.
-   Hỗ trợ lựa chọn cấu hình mô hình nhận diện.
-   Tự động tối ưu việc xử lý theo tài nguyên CPU/GPU có sẵn.

### 3.3. Dịch thuật bằng AI

Hỗ trợ cấu hình các nhà cung cấp dịch thuật:

-   Google Gemini
-   Groq
-   Cerebras
-   OpenRouter
-   DeepSeek
-   OpenAI
-   Google Translate

Người dùng có thể chọn nhà cung cấp AI, nhập API Key và tùy chọn mô hình
ưu tiên. Nếu không chỉ định mô hình, phần mềm có thể tự lựa chọn theo
cấu hình hỗ trợ.

### 3.4. Lồng tiếng bằng AI

Phần mềm cung cấp hai hướng tạo giọng đọc:

**Giọng đọc Cloud -- Edge-TTS**

-   Có giọng nữ Việt Nam Hoài My.
-   Có giọng nam Việt Nam Nam Minh.
-   Không cần cài bộ mô hình giọng đọc Local riêng.

**Giọng đọc Local -- CPU Offline và nhân bản giọng nói**

-   Xử lý giọng đọc trên máy tính bằng CPU.
-   Hỗ trợ quy trình sử dụng giọng đọc Local và nhân bản giọng nói.
-   Cần cài thêm gói tài nguyên `VidSub_LocalVoice_Pack.zip`.

### 3.5. Biên tập và xử lý video

-   Chỉnh sửa nội dung từng câu phụ đề trước khi xuất.
-   Điều chỉnh tốc độ đọc và âm lượng nhạc nền.
-   Bật hoặc tắt lồng tiếng AI.
-   Bật hoặc tắt việc gắn phụ đề tiếng Việt trực tiếp vào video.
-   Tùy chỉnh vị trí và độ cao phụ đề.
-   Sử dụng hộp nền để che phụ đề gốc trên video.
-   Đồng bộ giọng đọc theo mốc thời gian cảnh (Scene-Lock).
-   Hỗ trợ xử lý đoạn im lặng và giảm âm lượng nhạc nền khi có lời thoại
    (Audio Ducking).

### 3.6. Xuất thành phẩm

-   Xuất video hoàn chỉnh định dạng MP4.
-   Tải riêng tệp phụ đề định dạng SRT.
-   Xem trước video sau khi xử lý.
-   Tiếp tục xử lý video khác; phần mềm có tùy chọn giải phóng bộ nhớ
    sau khi hoàn tất.

## 4. Quy trình hoạt động

``` text
Nhập liên kết video / Tải video từ máy tính
                    |
                    v
             Tải và chuẩn bị video
                    |
                    v
          Nhận diện lời thoại bằng Whisper
                    |
                    v
       Tạo nội dung phụ đề kèm mốc thời gian
                    |
                    v
             Dịch nội dung bằng AI
                    |
                    v
       Người dùng kiểm tra và chỉnh sửa bản dịch
                    |
                    v
             Tạo giọng đọc AI
                    |
                    v
      Đồng bộ giọng đọc và xử lý âm thanh/video
                    |
                    v
          Ghép phụ đề và xuất video MP4
                    |
                    v
             Tải video MP4 và tệp SRT
```

## 5. Công nghệ sử dụng

  Thành phần                  Công nghệ / dịch vụ
  --------------------------- ------------------------------------------------------
  Ngôn ngữ lập trình          Python, JavaScript
  Backend và máy chủ nội bộ   FastAPI
  Nhận diện giọng nói         Whisper / Faster-Whisper
  Dịch thuật                  Gemini, Groq, Cerebras, OpenRouter, DeepSeek, OpenAI
  Dịch thuật miễn phí         Google Translate
  Lồng tiếng Cloud            Edge-TTS
  Xử lý âm thanh và video     FFmpeg, FFprobe
  Giao diện                   HTML, CSS, JavaScript
  Kiểm tra dữ liệu            Pydantic

## 6. Cài đặt và khởi chạy

VidSub AI Pro được phân phối dưới dạng gói cài đặt dành cho Windows.

1.  Giải nén gói `VidSub_AI_Setup.zip`.
2.  Mở thư mục phần mềm vừa giải nén.
3.  Nhấp đúp vào tệp `run.bat`.
4.  Chờ ứng dụng khởi tạo máy chủ nội bộ và mở trình duyệt.
5.  Truy cập `http://127.0.0.1:8000` nếu trình duyệt không tự mở.
6.  Giữ cửa sổ terminal đang chạy trong suốt quá trình sử dụng phần mềm.

## 7. Kích hoạt bản quyền

Ở lần khởi chạy đầu tiên, phần mềm hiển thị cửa sổ kích hoạt bản quyền.

1.  Sao chép Hardware ID có định dạng tương tự `VIDSUB-XXXX-XXXX-XXXX`.
2.  Gửi Hardware ID cho quản trị viên qua Zalo hoặc Telegram.
3.  Chọn gói bản quyền 6 tháng hoặc 1 năm và thực hiện thanh toán.
4.  Chọn **"Tôi Đã Thanh Toán - Kiểm Tra Kích Hoạt"**.
5.  Phần mềm kiểm tra trạng thái bản quyền và mở khóa khi được xác nhận
    thành công.

Khi gia hạn bản quyền, người dùng không cần cài đặt lại phần mềm.

## 8. Cài đặt gói giọng đọc Local

Gói cài đặt chính `VidSub_AI_Setup.zip` đã có sẵn tính năng lồng tiếng
Cloud Edge-TTS.

Để sử dụng chế độ Local Offline hoặc nhân bản giọng nói, cần cài thêm
`VidSub_LocalVoice_Pack.zip`.

**Cách 1: Tải trực tiếp trong phần mềm**

1.  Chọn chế độ **Local Voice** trên giao diện.
2.  Nhấn **"Tải Gói Giọng Local"**.
3.  Chờ tải các tài nguyên cần thiết. Lần tải đầu tiên cần có kết nối
    Internet.

**Cách 2: Cài đặt thủ công**

1.  Giải nén `VidSub_LocalVoice_Pack.zip`.
2.  Đặt thư mục/tài nguyên được giải nén cùng cấp với `run.bat`.
3.  Kiểm tra để có cấu trúc thư mục:

``` text
Thư mục phần mềm/
├── run.bat
└── models/
    └── tts_local/
        └── v3nano/
```

## 9. Yêu cầu khi sử dụng

-   Máy tính chạy Windows.
-   Kết nối Internet khi kích hoạt bản quyền, tải video, sử dụng dịch vụ
    dịch thuật trực tuyến, Edge-TTS hoặc tải gói giọng Local lần đầu.
-   Dung lượng ổ đĩa phù hợp để lưu video đầu vào, dữ liệu tạm, mô hình
    và video đầu ra.
-   Hiệu năng CPU/GPU phù hợp với cấu hình nhận diện và xử lý video được
    lựa chọn.
-   Cài gói `VidSub_LocalVoice_Pack.zip` nếu muốn sử dụng tính năng
    giọng đọc Local.

## 10. Bản quyền và bảo mật

VidSub AI Pro sử dụng cơ chế kích hoạt bản quyền gắn với Hardware ID.
Một số thành phần liên quan đến bản quyền, cấu hình phân phối và tài
nguyên riêng không được công khai trong repository.

Người dùng cần tự bảo mật API Key và thông tin bản quyền của mình. Không
chia sẻ các thông tin này trong mã nguồn công khai hoặc ảnh chụp màn
hình.

## 11. Lưu ý sử dụng

-   Chất lượng nhận diện và dịch thuật phụ thuộc vào âm thanh nguồn,
    ngôn ngữ, nội dung video và dịch vụ AI được chọn.
-   Một số nhà cung cấp AI có giới hạn sử dụng, yêu cầu API Key hoặc
    chính sách tính phí riêng.
-   Tốc độ xử lý giọng đọc Local phụ thuộc vào cấu hình máy tính.
-   Người dùng chịu trách nhiệm tuân thủ điều khoản của nền tảng video,
    quyền tác giả và quy định pháp luật khi tải xuống, chỉnh sửa hoặc
    phân phối nội dung.

## 12. Tác giả

**Nguyễn Văn Cường**

-   GitHub: [Cuongm5](https://github.com/Cuongm5)
-   Repository: [tool_vidsub](https://github.com/Cuongm5/tool_vidsub)

------------------------------------------------------------------------

::: {align="center"}
**VidSub AI Pro --- Tự động hóa quy trình tạo phụ đề, dịch thuật và lồng
tiếng video bằng AI.**
:::
