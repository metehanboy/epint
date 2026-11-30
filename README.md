![EPINT Logo](logo.png)

# EPINT - EPİAŞ API Python Client

EPİAŞ API'lerine erişim sağlayan Python kütüphanesi.

## Kurulum

EPINT henüz PyPI'da yayınlanmadığı için GitHub'dan kurulum yapabilirsiniz:

```bash
pip install git+https://github.com/metehanboy/epint.git
```

veya geliştirme modunda:

```bash
pip install -e git+https://github.com/metehanboy/epint.git#egg=epint
```

Kurulumdan sonra:

```python
import epint as ep
```

## Kimlik Doğrulama

API'ye erişim için kullanıcı adı ve şifre ayarlanmalıdır:

```python
ep.set_auth("username", "password")
ep.set_mode("prod")  # veya "test"
```

## Kullanım

### Detaylı Kullanım Örnekleri

Belirli servisler için detaylı kullanım örnekleri ve açıklamalar:

- **[Wiki: Profil Katsayıları Rehberi](https://github.com/metehanboy/epint/wiki/Examples/Profile-Coefficients)**: Profil katsayıları hakkında detaylı wiki rehberi (Examples alt sayfası)
- **...

### Temel Yapı

```python
ep.[kategori].[method_adi](parametreler)
```

### Kategoriler

#### Şeffaflık (Seffaflik) Kategorileri

- **`seffaflik_electricity`** veya **`transparency`**: Elektrik şeffaflık verileri
- **`seffaflik_natural_gas`** veya **`naturalgas`**, **`cng`**, **`dogalgaz`**: Doğalgaz şeffaflık verileri
- **`seffaflik_reporting`** veya **`reporting`**: Raporlama verileri

#### Uzlaştırma (Reconciliation) Kategorileri

- **`reconciliation_invoice`** veya **`invoice`**: Fatura uzlaştırma
- **`reconciliation_bpm`** veya **`bpm`**: BPM uzlaştırma
- **`reconciliation_imbalance`** veya **`imbalance`**: Dengesizlik uzlaştırma
- **`reconciliation_market`** veya **`market`**: Piyasa uzlaştırma
- **`reconciliation_mof`** veya **`mof`**: MOF uzlaştırma
- **`reconciliation_res`** veya **`res`**: RES uzlaştırma
- **`pre_reconciliation`**: Ön uzlaştırma

#### Diğer Kategoriler

- **`gop`**: GOP servisleri
- **`customer`**: Müşteri servisleri
- **`demand`**: Talep servisleri
- **`grid`**: Şebeke servisleri
- **`registration`**: Kayıt servisleri
- **`balancing_group`**: Dengeleme grubu servisleri
- **`gunici`**: Gün içi servisleri
- **`gunici_trading`**: Gün içi ticaret servisleri
- **`index_ac`**: Endeks / Ek Tüketim servisleri
- **`teminat`**: Teminat servisleri (başlangıç, GÖGİ, ek, dengesizlik, risk, YEK, destekleme bedeli teminatları ve raporlar)

## Örnekler

### Temel Kullanım

```python
# Elektrik şeffaflık verileri
result = ep.seffaflik_electricity.mcp_data(
    start='2025-12-10',
    end='2025-12-11'
)

# Doğalgaz şeffaflık verileri
result = ep.seffaflik_natural_gas.consumer_count_export(
    period='2025-10-01',
    export_type='XLSX'
)
```

### Parametre Kullanımı

#### Tarih Parametreleri

Tarih parametreleri string veya datetime objesi olarak verilebilir:

```python
from datetime import datetime

# String format
ep.seffaflik_electricity.mcp_data(start='2025-12-10', end='2025-12-11')

# Datetime format
ep.seffaflik_electricity.mcp_data(
    start=datetime(2025, 12, 10),
    end=datetime(2025, 12, 11)
)
```

#### Sayfalama (Pagination)

Cevap sayfalıysa (`page.total`) tüm sayfalar otomatik çekilip `items` altında birleştirilir.
`page` verirseniz ya da `allData=False` derseniz yalnız o sayfa döner:

```python
# Tüm satırlar (sayfa başına 1000, hepsi çekilir); result['page']['complete'] == True
result = ep.customer.customer_list()

# Yalnız istenen sayfa
result = ep.customer.customer_list(page={'number': 2, 'size': 100})
result = ep.customer.customer_list(allData=False)
```

#### Uzun Tarih Aralıkları

EPİAŞ servisleri tek istekte servise özgü bir aralıktan fazlasını kabul etmez
(`(BUS)SEF1117 ... (3 MONTH) fazla olamaz!`). epint bu sınırı hatadan öğrenir, süreç boyunca
hatırlar ve `startDate`-`endDate` aralığını servisin kabul ettiği pencerelere bölüp birleştirir.
Günlük döngü kurmanıza gerek yok:

```python
# 11 ay saatlik üretim: 3 aylık 4 pencere, tüm sayfalar, tek çağrı
result = ep.transparency.realtime_generation(startDate="2026-01-01", endDate="2026-11-29")
result['items']      # tüm saatler
result['windows']    # [{'startDate', 'endDate', 'rows', 'totals'}, ...] (totals pencere başına)

# Otomatik bölmeyi kapatmak için
ep.transparency.realtime_generation(startDate="2026-01-01", endDate="2026-11-29", splitRange=False)
```

Hata mesajlarında TGT/ST gibi ticket header'ları `***` olarak maskelenir.

#### Bölge Parametreleri

Bölge parametreleri otomatik olarak varsayılan değerlerle doldurulur:

```python
# Varsayılan: region='TR1'
result = ep.demand.demand_forecast()

# Özel bölge
result = ep.demand.demand_forecast(region='TR2')
```

### Binary Response'lar (XLSX, PDF)

Export metodları binary format (XLSX, PDF) döndürür. Bu response'lar `io.BytesIO` objesi olarak döndürülür:

```python
# XLSX export
xlsx_data = ep.seffaflik_electricity.consumer_count_export(
    period='2025-10-01',
    export_type='XLSX'
)

# BytesIO objesi olarak döndürülür
with open('export.xlsx', 'wb') as f:
    f.write(xlsx_data.read())
```

### Fuzzy Matching

Method isimleri fuzzy matching ile bulunur, yani küçük yazım hataları tolere edilir:

```python
# Bu çağrılar aynı sonucu verir
ep.seffaflik_electricity.mcp_data(...)
ep.seffaflik_electricity.mcpData(...)
ep.seffaflik_electricity.mcp_data(...)
```

### Kategori Alias'ları

Bazı kategoriler için kısa alias'lar mevcuttur:

```python
# Aynı kategori
ep.transparency.mcp_data(...)  # seffaflik_electricity
ep.naturalgas.mcp_data(...)    # seffaflik_natural_gas
ep.invoice.list(...)           # reconciliation_invoice
ep.bpm.list(...)               # reconciliation_bpm
```

### Diğer Kategori Örnekleri

```python
# GOP (Gün Öncesi Piyasası) - özel service ticket akışı kullanır (TGT header gönderilmez)
result = ep.gop.contract_list()

# Kayıt / müşteri / talep / şebeke / dengeleme grubu servisleri
result = ep.registration.organization_query()
result = ep.customer.customer_list()
result = ep.demand.demand_forecast(region='TR1')
result = ep.grid.region_query()
result = ep.balancing_group.brg_query()

# Gün içi piyasası (GİP) ve gün içi ticaret servisleri
result = ep.gunici.list_contracts()
result = ep.gunici_trading.list_active_contract()

# Endeks / Ek Tüketim servisleri
result = ep.index_ac.index_query(
    consumptionPointId=200000000,
    lastReadDateAsPeriod='2025-08-01T00:00:00+03:00',
)
```

### Hata Ayıklama (Debug)

Gerçek HTTP isteği göndermeden, oluşturulacak request'i (headers/params/body) incelemek için `debug=True` geç:

```python
request_preview = ep.seffaflik_electricity.mcp_data(start='2025-12-10', end='2025-12-11', debug=True)
print(request_preview.headers, request_preview.params, request_preview.json)
```

`debug=True` verildiğinde HTTP isteği **gönderilmez**, `RequestModel` objesi döner.

## Özellikler

### Otomatik Parametre Dönüşümü

- **Tarih formatları**: String veya datetime objeleri otomatik olarak ISO formatına dönüştürülür
- **Sayısal formatlar**: Integer ve float değerler otomatik olarak doğru formata dönüştürülür
- **CamelCase/Snake_case**: Parametre isimleri otomatik olarak eşleştirilir

### Response İşleme

- **JSON Response'lar**: Otomatik olarak parse edilir ve schema'ya göre dönüştürülür
- **Binary Response'lar**: XLSX, PDF gibi binary içerikler `io.BytesIO` olarak döndürülür
- **RestResponse Wrapper**: RestResponse yapısındaki response'larda `body` otomatik olarak çıkarılır

### Hata Yönetimi

Hatalar otomatik olarak yakalanır ve detaylı hata mesajları gösterilir:

```python
try:
    result = ep.seffaflik_electricity.mcp_data(start='2025-12-10', end='2025-12-11')
except Exception as e:
    print(f"Hata: {e}")
```

## Method Bilgisi Görüntüleme

Endpoint objesini çağırmadan önce bilgilerini görmek için:

```python
# Endpoint bilgilerini görüntüle
print(ep.seffaflik_electricity.mcp_data)
```

Bu komut şunları gösterir:
- Method ve path bilgisi
- Parametreler ve tipleri
- Response yapısı
- Örnek değerler








## 📊 İstatistikler

### Repository İstatistikleri

- ⭐ **Stars**: 2
- 🍴 **Forks**: 1
- 👀 **Watchers**: 2
- 🐛 **Open Issues**: 0

### 📈 Trafik İstatistikleri

- 👁️ **Toplam Görüntülenme**: 29
- 👤 **Benzersiz Görüntüleyen**: 5
- 📥 **Toplam Clone**: 159
- 📥 **Benzersiz Clone**: 19
- 📊 **Son 7 Gün Görüntülenme**: 7
- 📊 **Son 7 Gün Benzersiz**: 2
- 📅 **Son Gün Görüntülenme**: 6
- 📅 **Son Gün Benzersiz**: 1
- 📊 **Son 7 Gün Clone**: 94
- 📊 **Son 7 Gün Clone (Benzersiz)**: 15
- 📅 **Son Gün Clone**: 27
- 📅 **Son Gün Clone (Benzersiz)**: 3

**En Popüler Sayfalar:**
  1. `/metehanboy/epint/wiki/Examples` - 6 görüntülenme (2 benzersiz)
  2. `/metehanboy/epint/tree/main/src/epint/endpoints` - 6 görüntülenme (1 benzersiz)
  3. `/metehanboy/epint` - 3 görüntülenme (2 benzersiz)
  4. `/metehanboy/epint/blob/main/src/epint/__init__.py` - 3 görüntülenme (1 benzersiz)
  5. `/metehanboy/epint/tree/main/src/epint` - 3 görüntülenme (1 benzersiz)

**En Popüler Referanslar:**
  1. `github.com` - 22 (1 benzersiz)

#### 📊 Görüntülenme Grafikleri

```mermaid
xychart-beta
    title "Günlük Görüntülenme (Son 14 Gün)"
    x-axis ["05/01", "06/01", "07/01", "08/01", "09/01", "10/01", "11/01", "12/01", "13/01", "14/01", "15/01", "16/01", "17/01", "18/01"]
    y-axis "Görüntülenme" 0 --> 13
    line [4, 12, 3, 1, 0, 1, 1, 0, 0, 1, 0, 0, 0, 6]
```

```mermaid
xychart-beta
    title "Benzersiz Görüntüleyen (Son 14 Gün)"
    x-axis ["05/01", "06/01", "07/01", "08/01", "09/01", "10/01", "11/01", "12/01", "13/01", "14/01", "15/01", "16/01", "17/01", "18/01"]
    y-axis "Benzersiz" 0 --> 2
    line [1, 1, 1, 1, 0, 1, 1, 0, 0, 1, 0, 0, 0, 1]
```


#### 📥 Clone Grafikleri

```mermaid
xychart-beta
    title "Günlük Clone (Son 14 Gün)"
    x-axis ["05/01", "06/01", "07/01", "08/01", "09/01", "10/01", "11/01", "12/01", "13/01", "14/01", "15/01", "16/01", "17/01", "18/01"]
    y-axis "Clone" 0 --> 33
    bar [30, 6, 9, 6, 3, 3, 8, 9, 3, 15, 6, 25, 9, 27]
```


### Pull Request İstatistikleri

- 📝 **Toplam PR**: 1
- ✅ **Açık PR**: 0
- 🔒 **Kapalı PR**: 1
- 🔀 **Birleştirilmiş PR**: 1

### Katkıda Bulunanlar

- [metehanboy](https://github.com/metehanboy) (76 katkı)
- [farukkornaz](https://github.com/farukkornaz) (1 katkı)
## Notlar

- İlk kullanımda kategori otomatik olarak yüklenir
- Authentication bilgileri her endpoint çağrısında kontrol edilir
- Test modunda test sunucularına, prod modunda production sunucularına bağlanılır
- GOP servisleri için özel authentication mekanizması kullanılır (TGT yerine `gop-service-ticket` header'ı)
- `ep.set_mode(...)` yalnızca tam olarak `"prod"` (case-insensitive) değerini prod olarak kabul eder; farklı/typo bir değer sessizce `"test"` moduna düşer — mode değerini sabit kodla, kullanıcı girdisinden almayın
- Method/parametre isimleri fuzzy matching ile eşleştirilir; belirsiz kısaltmalar kullanmaktan kaçının, tam swagger ismini veya snake_case karşılığını tercih edin
