// ============================================================================
// KASK USTU OTONOM ANTI-DRONE (C-UAS) - ON NVG FIRLATICI & ARKA DENGE KUTUSU
// ============================================================================
// Montaj Noktalari:
//   1. On Modul   : Kask On NVG (Wilcox Shroud) Yuvasina Gecmeli Blok
//   2. Arka Kutu  : Kask Arka Velcro / Counterweight Bolmesi
// Bilesenler:
//   - 4x 12mm Aluminyum Namlu (15 derece disa acili, 90mm uzunluk)
//   - Merkez Kevlar Ag Haznesi (48x48x35 mm)
//   - Arducam 120fps USB Kamera (38x38 mm) & Pololu VL53L1X ToF Sensor Yuvası
//   - 16g CO2 Kartus + Push-Type Valf & MG90S Mikro Servo Tetik Yatagi
// ============================================================================

$fn = 48;

// --- GENEL OLCULER (mm) ---
wall          = 2.6;
barrel_od     = 12.3;   // 12mm aluminyum boru icin 0.3mm gecme toleransi
barrel_depth  = 32.0;   // Borunun 3B blok icine gomulme derinligi
spread_angle  = 15.0;   // Namlularin disa acilma acisi (derece)

// --- NVG SHROUD (WILCOX TIPI) BAGLANTI OLCULERI ---
nvg_w         = 36.0;
nvg_h         = 44.0;
nvg_t         = 6.5;

// --- ARKA DENGE KUTUSU (PI ZERO 2 W + 3S 1000MAH LIPO + UBEC) ---
rear_l        = 88.0;
rear_w        = 62.0;
rear_h        = 34.0;

module front_launcher_module() {
    difference() {
        union() {
            // 1. Ana On Govde Blogu (Ag Haznesi + Sensor & Valf Tasiyici)
            cube([68, 76, 62], center = true);

            // 2. Arka NVG Shroud Gecme Takozu (Kask on yuvasina girer)
            translate([-34 - nvg_t/2, 0, -4])
                cube([nvg_t, nvg_w, nvg_h], center = true);

            // 3. Alt Pnömatik CO2 & MG90S Servo Destek Uzantisi
            translate([-8, 0, -39])
                cube([56, 46, 18], center = true);
        }

        // --- IC BOSALTMALAR ---
        // A. Merkez Kevlar Ag Haznesi (On yuzden acik, 1.5x1.5m ag katlama yuvasi)
        translate([12, 0, 2])
            cube([48, 44, 34], center = true);

        // B. 4 Adet 15 Derece Disa Acili 12mm Namlu Yuvasi (4 Kosede)
        for (sy = [-1, 1]) {
            for (sz = [-1, 1]) {
                translate([18, sy * 25, sz * 19 + 2])
                rotate([0, 90 - sz * spread_angle, sy * spread_angle])
                    cylinder(h = barrel_depth + 10, d = barrel_od, center = true);
            }
        }

        // C. Pnömatik Gaz Dagitim Kanallari (Alt manifolddan 4 namlu arkasina)
        for (sy = [-1, 1]) {
            for (sz = [-1, 1]) {
                translate([2, sy * 16, sz * 12 - 4])
                rotate([0, 55, sy * 18])
                    cylinder(h = 34, d = 4.5, center = true);
            }
        }

        // D. Arducam 120fps Global Shutter Kamera Yuvasi (Ust Orta)
        translate([26, 0, 24.5])
            cube([20, 38.5, 11], center = true);
        // Kamera Lens Acikligi (16mm cap)
        translate([34, 0, 24.5])
        rotate([0, 90, 0])
            cylinder(h = 12, d = 16.5, center = true);

        // E. Pololu VL53L1X ToF Mesafe Sensor Yuvasi (Alt Orta)
        translate([28, 0, -21])
            cube([16, 18.5, 11], center = true);
        // ToF Optik Pencere Acikligi
        translate([34, 0, -21])
        rotate([0, 90, 0])
            cylinder(h = 12, d = 10.0, center = true);

        // F. Alt Bolme: 16g CO2 Kartus + Push-Type Valf Yatagi
        translate([-12, -8, -39])
        rotate([0, 90, 0])
            cylinder(h = 52, d = 22.8, center = true);

        // G. Alt Bolme: MG90S Mikro Servo Yatagi (Valf dugmesine basacak konumda)
        translate([8, 11, -39])
            cube([23.5, 12.6, 19], center = true);

        // H. NVG Shroud Kilitleme Pimi Deligi (M4)
        translate([-34 - nvg_t/2, 0, 10])
        rotate([90, 0, 0])
            cylinder(h = nvg_w + 4, d = 4.2, center = true);
    }
}

module rear_counterweight_box() {
    translate([0, 95, -31]) {
        difference() {
            // Dis Kutu
            cube([rear_l, rear_w, rear_h], center = true);
            // Ic Hacim (Pi Zero 2 W + 3S 1000mAh LiPo + UBEC)
            translate([0, 0, wall])
                cube([rear_l - 2*wall, rear_w - 2*wall, rear_h], center = true);
            // On Modüle Giden Kablo Cikis Kanali (USB OTG, I2C, PWM, 5V)
            translate([rear_l/2, 0, 6])
                cube([wall*3, 18, 10], center = true);
            // Kask Velcro Kayis Gecis Yarıkları (2 Adet)
            for (dx = [-24, 24]) {
                translate([dx, 0, -rear_h/2 + 1.5])
                    cube([4.0, rear_w + 4, 3.2], center = true);
            }
        }
    }
}

// Parcalari baski tablasina yerlestir
front_launcher_module();
rear_counterweight_box();