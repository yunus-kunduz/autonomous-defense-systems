# Saha Testi, Kalibrasyon ve Güvenlik Kontrol Listesi

Bu kontrol listesi; Cube Orange+ ve NVIDIA Jetson Orin Nano tabanlı otonom İHA platformunun gerçek saha uçuşları öncesinde uygulanması gereken zorunlu doğrulama adımlarını tanımlar.

## 1. Pervanesiz Masaüstü ve Donanım Doğrulaması
- [ ] **Pervane Güvenliği:** 1055 Karbon Fiber pervanelerin motor millerine takılı OLMADIĞINDAN emin olun.
- [ ] **Voltaj Kontrolü:** Matek BEC12S-PRO çıkışının multimetre ile tam `12.0V` verdiği doğrulandı.
- [ ] **TELEM2 İzolasyonu:** Cube Orange+ `TELEM2` portunun `5V` (Pin 1) hattının kesik/boşta olduğu, Jetson Orin Nano ile yalnızca `TX`, `RX` ve ortak `GND` hatlarının bağlı olduğu doğrulandı.
- [ ] **Anten Bağlantıları:** Here3+ GNSS, SIYI HM30 ve RadioMaster RP1 V2 ELRS antenlerinin RF modüllerine sıkıca takılı olduğu kontrol edildi.

## 2. Aviyonik ve Sensör Kalibrasyonu (Mission Planner)
- [ ] **İvmeölçer ve Pusula:** 6 eksen ivmeölçer ve Here3+ CAN1 harici pusula kalibrasyonları tamamlandı.
- [ ] **Seri Port Doğrulaması:**
  - `TELEM2` (`SERIAL2`): `MAVLink2` (`921600` baud) — Jetson Orin Nano haberleşmesi aktif.
  - `SERIAL3` (`GPS1`): Benewake TFmini-S LiDAR irtifa okuması (`sonarrange`) aktif.
  - `SERIAL4` (`GPS2`): RadioMaster RP1 ELRS alıcı (`CRSF`/RCIN) veri akışı aktif.
  - `SERIAL5` (`CONS`): Mateksys 3901-L0X Optical Flow veri akışı aktif; bu portta 5V yoktur, sensör 5V beslemesi UBEC/5V hattından verilmelidir.
- [ ] **Motor Dönüş Yönleri:** Mission Planner *Motor Test* sekmesinden DShot600 protokolü ile M1–M4 motorlarının dönüş yönleri (CW/CCW) doğrulandı.

## 3. RC Geçersiz Kılma (Override) ve Failsafe Testleri
- [ ] **Uçuş Modu Anahtarı:** RadioMaster TX12 Mark II üzerindeki 3 konumlu anahtarın `LOITER`, `GUIDED` ve `RTL` modlarına gecikmesiz geçiş yaptığı doğrulandı.
- [ ] **RC Failsafe:** Kumanda kapatıldığında otopilotun otomatik olarak `RTL` (Eve Dönüş) moduna geçtiği test edildi.
- [ ] **GCS / Companion Failsafe:** Jetson Orin Nano üzerindeki `hardware_ibvs_strike.py` durdurulduğunda (`Ctrl+C`) otopilotun otomatik `RTL` moduna döndüğü doğrulandı.
- [ ] **Geofence (Sanal Kafes):** Test sahası için maksimum irtifa (`FENCE_ALT_MAX`) ve yarıçap (`FENCE_RADIUS`) sınırları aktif edildi.

## 4. Pervanesiz IBVS Kapalı Döngü Masaüstü Testi
- [ ] İHA `GUIDED` moda alındı.
- [ ] `src/hardware_ibvs_strike.py` çalıştırıldı ve RPi Global Shutter kameranın önüne hedef nesne (araç/insan görüntüsü) getirildi.
- [ ] Hedef sağa/sola ve yukarı/aşağı hareket ettirildiğinde motor PWM çıkışlarının hedef yönüne doğru tepki verdiği doğrulandı.
