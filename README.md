# UZ ARENA ULTIMATE — flat ZIP edition

**ZIP ichida papkalar yo‘q.** Barcha loyiha fayllari ZIP ochilganda bitta joyda ko‘rinadi. `npm start` yoki Render ishga tushganda `prepare.js` kerakli ichki papkalarni avtomatik yaratadi.

## Ishga tushirish
- Node.js 20+ o‘rnating.
- Terminalda loyiha fayllari turgan joyga kiring.
- `npm install`
- `npm start`
- Brauzerda `http://localhost:3000` ni oching.

## Render
1. ZIP tarkibini GitHub repository ildiziga yuklang (ZIPning o‘zini emas, ichidagi fayllarni).
2. Render’da **New → Blueprint** orqali repository’ni tanlang.
3. `render.yaml` Node web service va PostgreSQL sozlamalarini beradi.
4. `PUBLIC_URL` ni HTTPS manzilingizga moslang.

## ZIP tarkibi
Asosiy fayllar ildizda; `src__...` va `public__...` nomlari ichki yo‘llarning tekis ko‘rinishidir. `prepare.js` ularni avtomatik ravishda server talab qiladigan papkalarga joylaydi.

## O‘yin imkoniyatlari
- Express + Socket.IO multiplayer xonalari (standart 10 o‘yinchi).
- PostgreSQL akkauntlar, bcrypt parol xeshlash, JWT.
- FFA, Team Battle va boshlang‘ich Zombie Survival rejimlari.
- Uchta arena, procedural 3D geometriya va virtual avatarlar.
- Desktop va mobil boshqaruv, chat, WebRTC ovoz signalizatsiyasi.
- Kamera fon rejimi va mos qurilmalarda WebXR AR kirishi.

## Muhim cheklovlar
Bu — ishlaydigan MVP poydevori, tayyor AAA yoki ommaviy ishga tushirishga sertifikatlangan mahsulot emas. Kamera rejimi virtual o‘yinni kamera tasviri ustiga chiqaradi; real sirtlarga aniq joylashtirish uchun shared spatial anchors hali yo‘q. Masofadagi o‘yinchilar umumiy virtual arena koordinatalarida o‘ynaydi, bir xil fizik xonada emas. Ovoz uchun faqat STUN mavjud; ishonchli ulanish uchun TURN server kerak. Kuchli anti-cheat, moderatsiya, rate limiting, account recovery, maxsus 3D modellar/animatsiyalar, audio, xavfsizlik auditi va yuklama sinovlari ommaviy relizdan oldin qo‘shilishi kerak.

Barcha janglar faqat o‘yindagi xayoliy avatarlar bilan bo‘ladi.
