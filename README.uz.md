<div align="center">

<img src="docs/images/hero.webp" width="100%" alt="Ish stoliga qor yog'adi va oynalar ustiga yig'iladi. Pingvincha archa yonida qor bola yasaydi, keyin sichqoncha uni ko'tarib, oyna tepasiga o'tqazadi.">

# Snow Penguin

Windows ish stolida sokin qor, burchakda esa qor bola yasaydigan kichkina pingvincha.

<a href="https://github.com/Shaxriyor16/snow-penguin/releases/latest/download/SnowPenguin.msi"><img src="docs/images/uz/download.svg" height="64" alt="Windows uchun yuklab olish"></a>

Bepul · 21 MB · 64 bitli Windows 11 yoki Windows 10 (1809 va undan yangi)

[English](README.md) · **O'zbekcha** · [Русский](README.ru.md)

</div>

Qor fon rasmi va ochiq oynalaringiz ustidan yog'adi, oynalar tepasiga va ekran pastiga yig'iladi. Burchakda chiroqlari yonib turgan kichkina archa bor. Uning yonida pingvincha yog'gan qorni yumalatib shar qiladi, ustma-ust qo'yadi va qor bolani bezaydi.

U vaqti-vaqti bilan qarab zavqlanish uchun. Parchalar kam, mayda va sekin, bosishlaringiz ulardan o'tib, ostidagi oynaga tegadi.

## Sichqoncha bilan o'ynash

<p align="center">
<img src="docs/images/uz/lift.webp" width="49%" alt="Sichqoncha pingvinchani qorli oyna tepasida ko'tarib turibdi">
<img src="docs/images/uz/build.webp" width="49%" alt="Qor shari sichqoncha bilan qor bola ustiga qo'yilyapti">
</p>

- **Pingvinchani ko'taring** va xohlagan joyga olib boring. Qo'yib yuborsangiz, lop etib qorga tushadi. Oyna tepasiga qo'ysangiz, oyoqlarini osiltirib o'tiradi.
- **Qor bolani o'zingiz yasang.** Archa yonidagi qorni bosib torting, shar bo'ladi. Sharlarni ustma-ust qo'ying. Qalpoq, sharf, sabzi va shoxlar archa tagidagi kichik binafsha qutida.
- **Oynani suring**, ustidagi qorning bir qismi to'kiladi.

## O'rnatish

1. [SnowPenguin.msi](https://github.com/Shaxriyor16/snow-penguin/releases/latest/download/SnowPenguin.msi) faylini yuklab oling va oching. Administrator ruxsati kerak emas, o'rnatilishi bilan qor yog'a boshlaydi.
2. Windows "Windows protected your PC" degan oyna chiqarishi mumkin. Pullik imzo sertifikati yo'q yangi dasturlarda shunday bo'ladi, bu dasturda ham bunday imzo yo'q. **More info**, keyin **Run anyway** ni bosing. Brauzer ham faylni saqlab qolish-qolmaslikni so'rashi mumkin.

Smart App Control yoqilgan bo'lsa, Windows imzosiz dasturlarni butunlay to'sadi. Faqat shu dastur uchun uni o'chirmang.

**O'rnatmasdan ishlatish:** [SnowPenguin-portable.zip](https://github.com/Shaxriyor16/snow-penguin/releases/latest/download/SnowPenguin-portable.zip) ni yuklab oling, butun papkani arxivdan chiqaring va `SnowPenguin.exe` ni oching.

Fayl to'liq yuklanganini bilish uchun `certutil -hashfile SnowPenguin.msi SHA256` natijasini [SHA256SUMS.txt](https://github.com/Shaxriyor16/snow-penguin/releases/latest/download/SHA256SUMS.txt) bilan solishtiring.

## Sozlash

<p align="center"><img src="docs/images/uz/menu.webp" width="80%" alt="Soat yonidagi menyu, unda qorning to'rt xil miqdori bor"></p>

Snow Penguin'ning o'z oynasi yo'q. Soat yonidagi pingvinchali belgini bosing, menyu ochiladi. Belgi ko'rinmasa, shu yerdagi kichik strelkani bosing yoki Snow Penguin'ni Start menyusidan yana bir marta oching.

Menyuda qor miqdori va archaning joyi tanlanadi. Archani, pingvinchani, oynalardagi qorni va sichqoncha bilan o'ynashni o'chirib qo'yish yoki qorni to'xtatib turish mumkin. Dastur Windows bilan birga faqat o'zingiz yoqsangiz ochiladi. Menyu o'zbek, rus va ingliz tillarida.

## Yengil va maxfiy

- Dastur o'zi yaratilgan noutbukda 30 MB ga yaqin xotira va protsessorning 1 foizidan ancha kam qismini oladi. Harakatdagi qorni chizish uchun Windows'ning o'zi ham ozgina ishlaydi.
- Batareyada qor tejamliroq yog'adi, to'liq ekranli video va o'yinda yashirinadi. Yashiringanda, pauzada va ekran qulflanganda butunlay to'xtaydi.
- Internetga ulanmaydi. Reklama ham, hisob ham, ma'lumot yig'ish ham yo'q. Qor to'g'ri tushishi uchun oynalarning joyini biladi, ichidagi narsalarni esa o'qimaydi. Batafsil: [PRIVACY.md](PRIVACY.md) (inglizcha).

## O'chirib tashlash

Settings > Apps > Installed apps bo'limini oching, Snow Penguin'ni topib, **Uninstall** ni bosing. Dastur o'zi yopiladi, ortidan hech narsa qolmaydi. O'rnatmasdan ishlatgan bo'lsangiz, menyudan **Chiqish** ni tanlang, keyin uning papkasini va `%LOCALAPPDATA%\SnowPenguin` papkasini o'chiring.

## Kodidan yig'ish

Windows va Python 3.12 kerak.

```
pip install -r release/requirements.txt
python release/build.py
```

O'rnatgich va ZIP `release/out` papkasida paydo bo'ladi. Dasturni to'g'ridan-to'g'ri koddan ochish uchun `snowy/snowy.pyw` ni ishga tushiring.

Dastur Python va Qt (PySide6) bilan yozilgan. Har bir parcha, igna va patni kod chizadi: dastur kodida bitta ham rasm fayli yo'q. Hozircha faqat Windows 11 da sinalgan, Windows 10 dagi natijangizni yozsangiz, xursand bo'laman.

## Litsenziya

Snow Penguin'dan uyda ham, ishda ham bepul foydalaning. Kodini o'qish va o'zingiz uchun yig'ish mumkin, lekin bu ochiq litsenziyali loyiha emas: hamma huquqlar himoyalangan, [LICENSE](LICENSE) ga qarang. Qt LGPLv3 bo'yicha ishlatilgan, matnlari [snowy/licences](snowy/licences) papkasida.

Xato topdingizmi yoki taklifingiz bormi? [Issues](https://github.com/Shaxriyor16/snow-penguin/issues) bo'limiga yozing.
