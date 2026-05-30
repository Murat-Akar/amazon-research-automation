# BUSINESS_RULES.md — İş Karar Mantığı

Bu dosya, sistemin her aşamasında kullanılacak iş kararlarını açıklar.
Kodun "ne yapacağını" değil, "neden öyle yapacağını" anlatır.
Scoring engine, filter engine ve profitability hesaplamalarında bu kurallara uyulmalıdır.

---

## 1. Manuel İş Akışı (Sistemin Taklit Ettiği)

Kullanıcının manuel araştırma süreci şu adımlardan oluşur:

1. Amazon New Releases'ta ürün gez
2. İlginç ürünü Amazon Search'te ara → aynı kategoride 50-70 rakip çıkar
3. Helium 10 Xray ile bu pazarı analiz et
4. Beğenilirse Alibaba'da tedarikçi bak, DDP tahmini yap
5. Helium 10 Profitability Calculator'da ROI hesapla
6. ROI %120-135 bandındaysa devam et, değilse geç

Sistemin görevi bu akışı hızlandırmak ve ölçeklendirmektir.
**Sistem karar vermez — puanlar ve sıralar. Final karar her zaman insana aittir.**

---

## 2. Ürün Filtreleme Kuralları

### 2.1 Hard Filter — Kesin Eleme (Analiz yapma, token harcama)

Bu kategorilerdeki ürünler hiç analiz edilmez:
- Food / Grocery
- Chemical / Hazmat
- Supplements / Vitamins

**Neden hard filter?** Bu kategorilere kullanıcı hiç girmez.
Helium 10 / Keepa tokeni bu ürünlere harcanmamalıdır.

### 2.2 Soft Filter — Skora Yansır, Elemez

| Kural | İdeal | Kabul Edilebilir | Kötü |
|-------|-------|-----------------|------|
| Fiyat | $25–$50 | $15–$70 | <$15 veya >$70 |
| Ürün tipi | Mechanical/Simple | Household/Simple Electronic | High-tech Electronic/Complex |

**Neden soft filter?**
Kullanıcı $18'lik bir ürüne nadiren bakar ama bakabilir.
Bu yüzden tamamen eleme yerine düşük skor ver, listede aşağıya it.

### 2.3 Elektronik Ürün Ayrımı

"Elektronik = kötü" kuralı yanlıştır. Ayrım şöyle yapılmalı:

| Kategori | Örnek | Karar |
|----------|-------|-------|
| Basit elektronik / aksesuar | Elektrikli portable bidet, LED ışık, USB fan, mini pompa | Normal değerlendir |
| Orta seviye elektronik | Ring chime, bluetooth hoparlör, şarj aleti | Düşük skor — ama eleme |
| Yüksek teknoloji / karmaşık | Tablet, telefon, laptop, akıllı saat, drone | Eleme — private label için uygun değil |

**Kural:** Ürün basit bir mekanizma içeriyor ve private label'a uygunsa, elektronik olması sorun değil.
Karmaşık yazılım, marka bağımlılığı veya sertifikasyon gerektiriyorsa eleme.

---

## 3. Pazar Analizi Karar Mantığı

### 3.1 Pazarı "İyi" Yapan Şey

Kullanıcı bir pazarı değerlendirirken şu soruyu sorar:
**"Az reviewlu satıcılar bu pazarda para kazanıyor mu?"**

Bu, tek başına "average review kaç?" sorusundan çok daha önemlidir.

### 3.2 New Entrant Viability — En Kritik Metrik

Düşük reviewlu satıcı: 0–75 review arası

Bakılacak şeyler (önem sırasıyla):
1. **Düşük reviewlu satıcıların MEDYAN geliri** — ortalama değil, medyan kullan. Bir outlier tüm ortalamayı bozar.
2. **Düşük reviewlu satıcı sayısı** — 3'ten az ise pazar yeni girişe kapalı olabilir
3. **Bu satıcıların toplam gelirin yüzdesi** — %10 altındaysa giriş zor

**Kötü örnek (BBQ Blanket):**
- Average reviews: 214 — makul görünüyor
- Ama düşük reviewlu satıcıların gelirleri: $328, $370, $228 — hepsi $1,000 altı
- Total revenue: $206k — pazar da küçük
- Karar: GEÇ

**İyi örnek (Portable Bidet):**
- Average reviews: 346 — daha yüksek ama sorun değil
- Düşük reviewlu satıcılar (0, 1, 4, 5 review): aktif satış yapıyor
- Total revenue: $607k — pazar canlı
- 9/10 ürün $5,000+ gelir yapıyor
- Karar: İNCELE

### 3.3 Rekabet Seviyesi Eşikleri

Bu değerler sabit eşik değil, skor hesaplamada ağırlık olarak kullanılır:

| Average Reviews (Top 10) | Yorum |
|--------------------------|-------|
| < 100 | Çok düşük rekabet — ideal |
| 100–500 | Girilebilir — dikkatli değerlendir |
| 500–1500 | Yüksek rekabet — sadece çok iyi pazarda devam et |
| > 1500 | Geç — established oyuncular var |

### 3.4 Pazar Büyüklüğü Eşikleri

| Total Revenue | Yorum |
|---------------|-------|
| > $500k/ay | Büyük ve canlı pazar |
| $200k–$500k | Kabul edilebilir |
| < $200k | Küçük pazar — margin çok iyi olmadıkça geç |

### 3.5 Search Volume ve Trend

- Search volume tek başına yeterli değil — trendine bak
- Sezonluk ürünler riskli — skor düşür ama eleme
- Yıllık bazda büyüyen trend en değerli sinyal

---

## 4. Kârlılık Hesaplama Mantığı

### 4.1 Kullanıcının Yöntemi

Kullanıcı Helium 10 Profitability Calculator'da şunu yapar:
- Freight Cost = $0
- Unit Manufacturing Cost = DDP tahmini (üretim + kargo + gümrük hepsi dahil)
- FBA fee, storage fee otomatik hesaplanır
- Sonuçta **ROI per unit** değerine bakar

**DDP** = Delivered Duty Paid = ürün Amazon deposuna gelene kadar tüm maliyet

### 4.2 Hedef ROI Bandı

| ROI | Değerlendirme |
|-----|---------------|
| > %135 | Mükemmel |
| %120–%135 | İyi — devam et |
| %100–%120 | Kabul edilebilir — riskli |
| < %100 | Geç |

### 4.3 Hesaplama Formülü

```
Net Profit = Satış Fiyatı - DDP - FBA Fee - Storage Fee
ROI = (Net Profit / DDP) × 100
```

### 4.4 Kargo ve Boyut Faktörü

Kullanıcı DDP tahmininde şunları göz önünde bulundurur:
- Ürün hacimli mi? (kargo pahalılaşır)
- Ürün ağır mı? (kargo pahalılaşır)
- Bundle veya aksesuar eklenecek mi? (maliyet artar)

Sistem DDP'yi doğrudan bilemez. Alibaba'dan gelen unit cost'a tahmini kargo ekleyerek DDP aralığı üretmeli.

---

## 5. Alibaba Tedarikçi Değerlendirme

Kullanıcı Alibaba'da şunlara bakar:
- Verified supplier mi?
- Birden fazla tedarikçi var mı? (tek tedarikçi riski)
- Fiyat aralığı makul mu?

Sistem bu verileri çekip DDP tahminine dahil etmeli.

---

## 6. Puanlama Sistemi Notları

Roadmap'teki puanlama sistemi bu dosyadaki mantığa göre kalibre edilmelidir.

**En yüksek ağırlıklı metrikler (sırasıyla):**
1. New Entrant Viability (düşük reviewlu satıcıların medyan geliri)
2. ROI tahmini
3. Total revenue büyüklüğü
4. Trend yönü

**Yanıltıcı olabilecek metrikler:**
- Average review sayısı tek başına anlamsız — yeni girenlerin gelirine bak
- Yüksek search volume — trend düşüyorsa değersiz
- Çok satıcı sayısı — gelir dağılımına bak

---

## 7. Genel Prensipler

- Sistem "bu ürünü al" demez, "bu ürüne bak" der
- Bir metrik ne kadar iyi görünürse görünsün, tek başına karar verdirme
- Kullanıcı her zaman Helium 10'da manuel doğrulama yapar — sistem sadece shortlist üretir
- Puanlar göreceli sıralama içindir, mutlak doğruluk için değil
