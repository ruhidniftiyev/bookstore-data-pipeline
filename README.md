# Bookstore Sales Pipeline — Data Engineering test

**Python + PostgreSQL 16 | sadə, təkrarlana bilən ETL layihəsi**

Bu layihə onlayn kitab mağazasının 3 CSV faylını təmizləyərək PostgreSQL-ə yükləyir və 5 SQL hesabatı çıxarır. Noyabr yeniləməsi əlavə bonusdur. Məqsəd mürəkkəb texnologiya göstərmək deyil, **izah oluna bilən düzgün qərarlar** qəbul etməkdir.

## 1. Necə işə salmalı?

**Tələb:** Docker Desktop işləməlidir. Layihənin kök qovluğunda terminal açın:

```bash
docker compose up --build
```

Bu əmr PostgreSQL serverini işə salır, `etl.py` skriptini icra edir və **5 SQL sorğusunun nəticəsini** ekranda göstərir. Baza həcmi kiçikdir, əlavə konfiqurasiya tələb etmir. Şifrələr yalnız lokal demo üçündür; prod üçün istifadə etməyin.

```bash
# Eyni faylları yenidən yükləyib idempotentliyi yoxla:
docker compose run --rm app python etl.py

# BONUS: yeni sifarişləri əlavə et, köhnə statusları yenilə:
docker compose run --rm app python etl.py --november

# Bonus yükləməsindən sonra sifariş sayı 2372 olmalıdır:
docker compose exec db psql -U bookstore -d bookstore -c "SELECT COUNT(*) FROM fact_orders;"

# Python təmizləmə testləri (PostgreSQL tələb etmir):
docker compose run --rm app python -m unittest discover -s tests -v
```

**Gözlənilən saylar:** əsas yükləmə — **320 müştəri, 60 kitab, 2313 sifariş**; noyabr əlavə edildikdən sonra — **2372 sifariş**. Əsas faylı sonra yenə yükləsəniz, noyabrda dəyişmiş statuslar köhnə hala qayıtmır.

> Bu paketdəki Python təmizləmə testləri yoxlanılıb. Hazırlandığı mühitdə PostgreSQL/Docker serveri olmadığı üçün real PostgreSQL inteqrasiya icrası hələ yerli kompüterdə təsdiqlənməlidir.

## 2. Qovluqlar

```text
bookstore_pg_simple/
├── data/                    # 4 verilmiş CSV
├── etl.py                   # BÜTÜN Python pipeline: oxu, təmizlə, yüklə, hesabat ver
├── schema.sql               # 3 PostgreSQL cədvəli
├── sql/                     # 5 SQL sualı, hər biri ayrı faylda
├── tests/test_cleaning.py   # 3 kiçik test
├── compose.yaml             # PostgreSQL + Python
├── Dockerfile
├── requirements.txt
├── INTERVIEW_RU.md          # Rusca izah və müsahibə üçün sual-cavab
└── README.md
```

### Data axını

`CSV → Python (təmizləmə və yoxlama) → PostgreSQL (3 cədvəl) → 5 SQL hesabatı`

- `dim_customers` — müştərinin ID-si, adı, şəhəri, qeydiyyat tarixi, e-poçtu.
- `dim_products` — kitabın ID-si, adı, kateqoriyası, kataloq qiyməti.
- `fact_orders` — **1 sətir = 1 sifariş (`order_id`)**. Müştəri və kitab ID-ləri ilə ölçülərə bağlanır.

Bu, 2 ölçü + 1 fakt cədvəlindən ibarət kiçik **star schema**-dır. Mənbədə hər sifariş sətrində yalnız bir məhsul var. Qiymətlər `integer` qəpiklə saxlanılır ki, üzən nöqtəli hesablamada səhv yaranmasın. Gəlir **kataloq qiymətindən deyil**, sifarişin öz `unit_price` dəyərindən hesablanır.

## 3. Məlumat problemləri və qərarlar

| Müşahidə | Qərar və səbəb |
|---|---|
| `customers.csv`: 326 sətir, 6 təkrarlanan müştəri ID-si | `customer_id` üzrə 320 unikal müştəri; adın baş hərflərini normallaşdırırıq. |
| `orders_2026_08_10.csv`: 2425 sətirdə 25 təkrar sifariş | Eyni faylda ilk `order_id` saxlanır; DB `PRIMARY KEY` təkrara imkan vermir. |
| `Baki`, `BAKU`, ` Bakı`, `Gence`, `GANJA` və s. | Şəhərlər vahid ada çevrilir; gəlir eyni şəhər altında toplanır. |
| `biznes `, `TARIX`, `BƏDİİ`, `IT`, `usaq kitablari` və s. | Kateqoriya adları normallaşdırılır (`IT` → `Texnologiya`). Böyük `İ` Unicode problemi ayrıca nəzərə alınır. |
| `2025-06-25`, `31.12.2024`, `14/03/2025`, ISO və nöqtəli saat formatları | Python `datetime` ilə standart `DATE` və `TIMESTAMP` tiplərinə çevrilir. |
| `35,00`, `22 AZN`, `12.50` | `Decimal` ilə oxunur, tam ədəd qəpiklə saxlanır. |
| Kataloqda 2 boş qiymət (`P001`, `P045`) | `NULL` saxlanılır; qiymət uydurulmur. Faktın `unit_price` sahəsi doludur. |
| Bəzi müştərilərdə boş e-poçt | `NULL`; sifariş üçün lazım olan açar müştəri ID-sidir. |
| 44 sifarişdə müştəri yoxdur; 26 unikal sifariş `P999` kimi naməlum məhsula istinad edir | Bu sifarişlər fakt bazasına yazılmır. Olmayan əlaqə uydurmuruq. |
| 18 sifarişdə mənfi miqdar | Sətir rədd olunur, avtomatik refund sayılmır. |
| `COMPLETED`, `Completed`, `completed` | Hamısı `completed` olur. |
| Noyabrda köhnə sifarişlərin 8 statusu dəyişir | `ON CONFLICT DO UPDATE` və `source_priority` ilə mövcud sətir yenilənir, dublikat yaranmır. |

**Rəqəm yoxlaması:** 2425 xam sifariş − 25 təkrar = 2400 unikal; bunların 87-si səhvlərə görə rədd edilir, **2313** qalır. Problem səbəbləri bəzən eyni sifarişdə üst-üstə düşür: buna görə 44 + 26 + 18 = 88 səbəb, amma 87 rədd edilmiş unikal sifariş var.

**Noyabr bonusu:** 68 sətirdən biri müştərisizdir; 67 uyğun sətirin 8-i köhnə sifarişin statusunu yeniləyir, 59-u yeni sifarişdir. Yekun **2372** unikal sifarişdir.

**Statuslar barədə qərar:** `completed` sifarişlər gəlirə daxil edilir; `cancelled` və `refunded` bazada saxlanılır, amma gəlirə daxil edilmir. Sifariş sayı isə bütün **etibarlı statusları** sayır. Təkrarlanan müştəri faizi hesablananda məxrəc bütün 320 qeydiyyatlı müştəridir və 1-dən çox **etibarlı** sifarişi olanlar sayılır.

## 4. SQL nəticələri — yalnız ilk 3 CSV üzrə

Hər sorğunun SQL-i `sql/` qovluğunda ayrıca saxlanılır. Nəticələr verilmiş CSV-lərin yoxlanmış ilkin hesablamalarıdır; PostgreSQL-də işə saldıqda ekranda müqayisə edin.

### 1) Aylıq ümumi gəlir və sifariş sayı

| Ay | Etibarlı sifariş | Completed | Gəlir (AZN) |
|---|---:|---:|---:|
| 2026-08 | 786 | 637 | 15 136.80 |
| 2026-09 | 731 | 595 | 14 396.40 |
| 2026-10 | 796 | 658 | 14 839.60 |

**Cəmi completed gəliri: 44 372.80 AZN.**

### 2) Gəlirə görə ilk 5 kitab

| Məhsul | Kitab | Say | Gəlir (AZN) |
|---|---|---:|---:|
| P038 | Kitab 38 | 60 | 2 100.00 |
| P022 | Kitab 22 | 48 | 1 680.00 |
| P007 | Kitab 7 | 43 | 1 505.00 |
| P006 | Kitab 6 | 45 | 1 345.50 |
| P053 | Kitab 53 | 44 | 1 315.60 |

### 3) Şəhərlərə görə gəlir və müştərilər

| Şəhər | Müştəri sayı | Gəlir (AZN) |
|---|---:|---:|
| Bakı | 182 | 25 098.40 |
| Gəncə | 55 | 7 404.40 |
| Sumqayıt | 51 | 6 885.00 |
| Şəki | 21 | 3 358.20 |
| Lənkəran | 11 | 1 626.80 |

Müştəri sayı şəhərdə qeydiyyatdan keçmiş **unikal müştərilərin** sayıdır.

### 4) Birdən çox sifariş verənlərin faizi

**318 / 320 = 99.38%.** 320 — bütün qeydiyyatlı müştərilər; 318 — 1-dən çox etibarlı sifarişi olanlar.

### 5) Hər kateqoriyada gəlir üzrə 1-ci kitab

| Kateqoriya | Məhsul | Gəlir (AZN) |
|---|---|---:|
| Biznes | P007 | 1 505.00 |
| Bədii ədəbiyyat | P029 | 1 210.00 |
| Tarix | P038 | 2 100.00 |
| Texnologiya | P022 | 1 680.00 |
| Uşaq kitabları | P003 | 1 144.00 |

`ROW_NUMBER() OVER (PARTITION BY category ORDER BY revenue_cents DESC, product_id)` — hər kateqoriyanın birinci kitabını seçir; bərabərlikdə `product_id` həll edir.

### Bonusdan sonra aylıq hesabat (noyabr daxil)

| Ay | Sifariş sayı | Completed | Gəlir (AZN) |
|---|---:|---:|---:|
| 2026-08 | 786 | 635 | 15 099.80 |
| 2026-09 | 731 | 592 | 14 347.90 |
| 2026-10 | 796 | 655 | 14 788.60 |
| 2026-11 | 59 | 49 | 935.10 |

Keçmiş ayların gəliri azaldı, çünki noyabr faylı 8 əvvəlki sifarişin statusunu `refunded` etdi.

## 5. Etibarlılıq və kompromislər

- **İki dəfə işlətmək təhlükəsizdir:** `PRIMARY KEY` və `INSERT ... ON CONFLICT` eyni sifarişin iki dəfə yazılmasını əngəlləyir. Yeni noyabr məlumatı prioritetlidir.
- **Keyfiyyət yoxlamaları:** Python xətalı mənbə sətirlərini sayır və ekrana çıxarır. PostgreSQL `FOREIGN KEY` və `CHECK` ilə səhv əlaqə, mənfi miqdar və uyğunsuz statusların saxlanmasının qarşısını alır. Skriptdə ayrıca mənfi miqdar/qiymət yoxlaması da var.
- **Tranzaksiya:** Yükləmənin hansısa addımı xətaya düşərsə, dəyişikliklər bütövlükdə geri alınır.
- **Sadələşdirmə:** ayrıca logging framework, staging cədvəli, scheduler və müstəqil audit DB-si qurmamışam; kiçik test tapşırığı üçün əlavə mürəkkəblik yaradardı.

**Daha çox vaxt olsaydı:** rədd edilən sətirləri səbəbləri ilə ayrı `rejects.csv` faylına çıxarardım, böyük fayllar üçün `COPY`/staging istifadə edərdim və PostgreSQL inteqrasiya testlərini CI-da işə salardım.

---

Tapşırığa sərf etdiyim təxmini vaxt: **Təxmini 7 saat(ilkin baxış, coding, AI Prompting, review, testing və pushing nəzərə alınmaqla)**.

AI istifadəsi: **ChatGPT-dən Python/SQL qaralamasını sadələşdirmək, təmizləmə qərarlarını yoxlamaq və README-ni hazırlamaqda istifadə etmişəm; kodu özüm oxuyub yerli PostgreSQL-də test etdikdən sonra təhvil verirəm. [Son cümləni yalnız bunu həqiqətən etdikdən sonra saxlayın.]**
