# Sistem Mimarisi ve IBVS Kontrol Matematiği

## 1. Donanım ve Haberleşme Mimarisi
Sistem, düşük seviyeli uçuş stabilizasyonu ile yüksek seviyeli görüntü işleme görevlerini birbirinden ayıran iki katmanlı bir mimari kullanır:
- **Uçuş Kontrol Katmanı (Cube Orange+ / ArduCopter):** IMU, Here3+ CAN GNSS, TFmini-S LiDAR ve Mateksys Optical Flow verilerini EKF3 filtresinde birleştirerek konum ve yönelim kontrolünü sağlar.
- **Görev Bilgisayarı Katmanı (NVIDIA Jetson Orin Nano):** RPi Global Shutter MIPI kameradan aldığı görüntüleri YOLOv8n modeli ile işler ve `921600` baud hızında UART (`MAVLink2`) üzerinden `SET_POSITION_TARGET_LOCAL_NED` hız komutları üretir.

## 2. Koordinat Dönüşümü ve 3B Perspektif Projeksiyon (SITL)
Simülasyon ortamında (`src/sim_ibvs_strike.py`), dünya koordinat sistemindeki ($\text{NED}$) sabit hedefin $(T_X, T_Y)$ İHA gövde eksenine ($\text{BODY\_NED}$) dönüşümü İHA'nın anlık konumu $(n_x, n_y, h)$ ve sapma açısı $(\psi)$ kullanılarak hesaplanır:

$$\begin{bmatrix} b_x \\ b_y \end{bmatrix} = \begin{bmatrix} \cos\psi & \sin\psi \\ -\sin\psi & \cos\psi \end{bmatrix} \begin{bmatrix} T_X - n_x \\ T_Y - n_y \end{bmatrix}$$

İğne deliği kamera modeli (pinhole camera model) ve odak uzaklığı $f = 450\text{ px}$ ile hedefin $640 \times 480$ görüntü düzlemindeki piksel koordinatları $(u, v)$ elde edilir. Sentetik kamerada ufuk çizgisi $v_{\text{horizon}} = 200\text{ px}$, IBVS hata merkezi ise $(u_0, v_0) = (320, 240)$ alınır:

$$u = 320 + f \frac{b_y}{b_x}, \quad v = 200 + f \frac{h}{b_x}$$

## 3. Image-Based Visual Servoing (IBVS) Kontrol Yasası
Hedef sınırlandırıcı kutusunun (bounding box) merkezi $(u_c, v_c)$ ile kamera optik merkezi $(u_0, v_0) = (320, 240)$ arasındaki piksel hataları tanımlanır:

$$e_x = u_c - u_0, \quad e_y = v_c - v_0$$

Bu hataları sıfıra yakınsatmak için gövde ekseninde ileri hız ($v_x$), dikey dalış hızı ($v_z$) ve sapma açısal hızı ($\dot{\psi}$) üretilir:

$$\dot{\psi} = K_{\psi} \cdot e_x$$

$$v_z = \text{clamp}\left(v_{z,\text{base}} + K_z \cdot e_y,\ v_{z,\min},\ v_{z,\max}\right)$$

İrtifa ($h \le 3.0\text{ m}$) veya yatay yaklaşma mesafesi ($d \le 4.0\text{ m}$) terminal eşiğinin altına indiğinde görev tamamlanır ve otopilot `RTL` moduna geçirilir.
