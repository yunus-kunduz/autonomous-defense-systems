// ============================================================================
// Mark4 v2 10" Otonom IHA - Egitim/Test Faydali Yuk Muhafazasi (Inert Payload)
// ============================================================================
// Bilesenler:
//   - On Burun: Makarali Micro Limit Switch yuvasi
//   - Orta Bolme: Inert Balast Odasi (Kum / Celik Bilye ile CG dengesi)
//   - Arka Bolme: RC PWM Elektronik Anahtar & Kablo Odasi
//   - Ust Flans: 30.5x30.5 mm (M3) Standart Ucus Kontrol/Govde Montaj Delikleri
// ============================================================================

$fn = 48;

// --- ANA GOVDE OLCULERI (mm) ---
length_total = 140.0;   // Toplam uzunluk (burun ucu haric)
nose_length  = 24.0;    // Aerodinamik pahli burun uzunlugu
width_total  = 64.0;    // Dis genislik
height_total = 52.0;    // Dis yukseklik
wall         = 2.4;     // Duvar et kalinligi

// --- MONTAJ FLANSI (30.5x30.5 mm M3) ---
mount_pitch  = 30.5;
m3_hole_d    = 3.2;
flange_w     = 46.0;
flange_t     = 3.5;

// --- ON BURUN MICRO SWITCH YUVASI ---
sw_w         = 10.5;    // Switch genisligi
sw_h         = 14.5;    // Switch yuksekligi
sw_depth     = 18.0;    // Govde icine gomulme derinligi

module main_body() {
    difference() {
        union() {
            // 1. Ana Dikdortgen Govde
            cube([length_total, width_total, height_total]);

            // 2. Aerodinamik Pahli On Burun (X = length_total yonunde)
            translate([length_total, 0, 0])
            hull() {
                cube([0.1, width_total, height_total]);
                translate([nose_length, (width_total - 26)/2, 6])
                    cube([0.1, 26, height_total - 12]);
            }

            // 3. Ust Montaj Flansi (Govde alt plakasina M3 vida baglantisi icin)
            translate([(length_total - flange_w)/2, (width_total - flange_w)/2, height_total])
                cube([flange_w, flange_w, flange_t]);
        }

        // --- IC BOSALTMALAR ---
        // A. Arka Elektronik Bolmesi (RC PWM Switch + Kablolar)
        translate([wall, wall, wall])
            cube([48.0, width_total - 2*wall, height_total - wall + 0.1]);

        // B. Orta Inert Balast Odasi (Agirlik Merkezi / CG Dengesi icin)
        translate([wall + 48.0 + wall, wall, wall])
            cube([length_total - 48.0 - 3*wall, width_total - 2*wall, height_total - wall + 0.1]);

        // C. Bolmeler Arasi Kablo Gecis Kanali
        translate([48.0, (width_total - 14)/2, wall + 4])
            cube([wall * 3, 14, 12]);

        // D. Arka Kapak Kablo Cikis Yuvasi (Servo & Guc Kablolari icin)
        translate([-0.1, (width_total - 16)/2, height_total - 14])
            cube([wall + 0.2, 16, 10]);

        // E. On Burun Ucu Makarali Micro Switch Yuvasi (Tekerlek 4mm disari tasar)
        translate([length_total + nose_length - sw_depth, (width_total - sw_w)/2, (height_total - sw_h)/2])
            cube([sw_depth + 1.0, sw_w, sw_h]);

        // F. Burun Ucu Switch Kablo Tuneli (Ic bolmeye ulasan)
        translate([length_total - 2.0, (width_total - 8)/2, (height_total - 8)/2])
            cube([nose_length - sw_depth + 4.0, 8, 8]);

        // G. 30.5x30.5 mm M3 Montaj Delikleri
        for (dx = [-mount_pitch/2, mount_pitch/2]) {
            for (dy = [-mount_pitch/2, mount_pitch/2]) {
                translate([length_total/2 + dx, width_total/2 + dy, height_total - 0.1])
                    cylinder(h = flange_t + 0.5, d = m3_hole_d);
            }
        }
    }
}

// --- UST KAPAK (Balast ve Elektronik Bolmesini Kapatir) ---
module top_lid() {
    translate([0, width_total + 15, 0]) {
        difference() {
            union() {
                cube([length_total, width_total, wall]);
                // Ic gecme dudagi (yazdirirken ustte kalir; montajda kapak cevrilir)
                translate([wall + 0.3, wall + 0.3, wall])
                    cube([length_total - 2*wall - 0.6, width_total - 2*wall - 0.6, 2.0]);
            }
            // Ust flans gecis boslugu
            translate([(length_total - flange_w)/2 - 0.4, (width_total - flange_w)/2 - 0.4, -0.1])
                cube([flange_w + 0.8, flange_w + 0.8, wall + 2.5]);
        }
    }
}

// Parcalari baski tablasina yerlestir
main_body();
top_lid();