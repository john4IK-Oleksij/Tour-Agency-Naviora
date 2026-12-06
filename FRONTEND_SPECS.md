# 🎨 FRONTEND_SPECS: Naviora Travel — Посторінковий аудит та вирівнювання UI

> **Призначення:** єдине джерело правди для фронтенду перед фінальною Ітерацією 20 (Deploy).  
> **Головний взірець:** Figma UI Kit — `Naviora - Travel Website UI Kit` ([Figma Board `node-id=1403-0`](https://www.figma.com/design/rq3ut7SwR3Vn7JBItzSFOr/Naviora---Travel-Website-UI-Kit-FREE-Figma--Community---Copy-?node-id=1403-0), `fileKey: rq3ut7SwR3Vn7JBItzSFOr`)  
> **Допоміжне джерело:** готова авторська верстка `d:\Projects\Naviora\src\components\` (HTML + SCSS + JS)
> **Пріоритет:** логіка ціноутворення, симуляції та повідомлень визначена в [SPECS.md](./SPECS.md) і [spec-correct.md](./spec-correct.md); цей файл не перевизначає її.

---

## ⚠️ Warning! Обов'язкові правила фронтенду (читати перед КОЖНИМ кроком)

1. **Головний взірець — Figma (`node-id=1403-0`). ЖОДНОЇ верстки «з голови» та «на око»:**
   - Звіряти екран із доступним макетом Figma та наявними компонентами; старий локальний фронтенд є необов'язковим джерелом.
   - **Якщо доступна готова верстка відрізняється від макета Figma — STOP → питати користувача. Якщо джерела недоступні і для зміни не вистачає наявних компонентів — також питати користувача.**
   - **Якщо в Figma є дублі сторінок (`Home 1` / `Home 2`, `Detail 1` / `Detail 2` тощо):** пріоритетом є варіант, який **уже зверстаний** у проєкті; якщо жоден не зверстаний або є сумнів — **STOP → питати користувача**.
2. **True BEM SCSS + чистий CSS:**
   - Усі стилі ведуться в `src/scss/` (`naviora.scss` + модулі) і компілюються в `static/css/naviora.css` (завжди перевіряти, що модуль підключений через `@use` і оновлено `?v=...` у `base.html`).
   - **0 `!important`**, **0 inline `style="..."`**.
3. **Заборона «стрибання» на hover (No Jump):**
   - Жодного `transform: translateY(...)` на картках, кнопках чи блоках.
   - На картках турів ховери розділені: картка = зелена рамка; заголовок = підкреслення; фото = делікатне `scale(1.03)` лише при наведенні на фото.
4. **Реальні дані, мова та без емодзі:**
   - Увесь публічний UI — **англійською** (`LANGUAGE_CODE = "en"`).
   - **Уникати емодзі** в UI (замість емодзі — чистий текст або SVG-іконки).
   - Підсумки бронювання, знижки й оцінки — з двома знаками після коми відповідно до [spec-correct.md](./spec-correct.md).
   - Жодних `[object Object]`, заглушок або порожніх полів після міграцій.
5. **Посторінковий STOP-gate:**
   - Правимо **по 1 сторінці за раз**, перезапускаємо сервер, показуємо результат → ставимо `[x]` лише після візуального підтвердження користувача.

---

## 📋 Посторінковий чекліст (від Header/Home до 404)

### 1. [x] Header & Footer (`templates/partials/header.html`, `footer.html`)
- [ ] **Header:** логотип `Naviora` (виконує роль Home), меню `Tours · Guides · Build Tour · Blog · About · Contact` (без `Home` і без мови).
- [ ] Справа для авторизованих: `Wishlist` (із круглим зеленим бейджем-лічильником у куті), дзвіночок сповіщень (із зеленою точкою + випадаючий список + посилання на Message Center), аватар користувача (веде в кабінет). Без `Logout` у хедері.
- [ ] Справа для гостей: `Login` + `Sign up`.
- [ ] Адаптивне бургер-меню на планшеті/мобільному (`<= 768px` аж до `320px`).
- [ ] **Footer:** 4 колонки за макетом (Logo + опис, About, Support, Join our Community з AJAX-підпискою `/api/v1/newsletter/subscribe/`) + нижній копірайт.

### 2. [x] Home Page (`/` — `templates/home.html`)
- [ ] Hero-секція з фоном `hero-bg.jpg`, заголовком, кнопкою `Start now` та 4-польною формою пошуку (Location автокомпліт, Date від сьогодні, Guests default 1, Activity/Transport + Advanced Filters).
- [ ] Секція **Discover Weekly** (таби Domestic / Foreign + 4-колонкові картки `.tourcard` 1-в-1).
- [ ] Секція **Find Travel Perfection** (3 кроки з кольоровими іконками).
- [ ] Секція **Discover Our Travel Guideline** (текст + 3 галочки + фото `beach.jpg`).
- [ ] Секція **Stats Counter Bar** (28K / 12K / 64K / 14K).
- [ ] Секція **Popular Destinations** (картки міст).
- [ ] Секція **What our happy clients say** (адаптивна пунктирна SVG-крива + літачки + Swiper до `320px`, шапка зліва + кнопка справа).
- [ ] Секція **Book a ticket & just leave** (банер/відео).
- [ ] Секція **Travel Tips & Advice** (останні статті блогу).

### 3. [x] Tours Catalog (`/tours/` — `templates/tours/tour_list.html`)
- [ ] Панель фільтрів (країна, тип туру, транспорт, сортування — кастомні зелені `.nv-select`).
- [ ] 4-колонкова сітка карток `.tourcard` (1-в-1 за макетом: кольоровий бейдж, акуратне контурне/червоне серце, рандомний перекреслений `old_price`, розділювач, рейтинг).
- [ ] Секція **Discover more** + секція **Join our newsletter** (оригінальна сітка `.subscribe` з 4 фото та хмарками).

### 4. [x] Tour Detail & Gallery (`/tours/<slug>/`, `/tours/<slug>/gallery/`)
- [ ] Шапка туру: breadcrumbs, заголовок, рейтинг/країна/бейдж, кнопки Share + Heart (без дублюючого серця на hero-фото).
- [ ] Hero-фото + кнопка `Show all photos (N)`.
- [ ] **Overview**, **Amenities** (3 колонки з різними тематичними SVG-іконками), **Included / Excluded** (жовті галочки / рожеві хрестики), **Tour Plan** (Day 01/02/03), **Tour Map** (сірий плейсхолдер), **Reviews** (лише після `COMPLETED` бронювання, дефолт `0.0`).
- [ ] **Sticky Booking Aside:** ціна за людину, гості, дата, фіксована тривалість пакета, серверна перевірка промокоду та підсумок за формулою з [spec-correct.md](./spec-correct.md). Не пропонувати зміну ночей або транспорту, якщо вони не впливають на бронювання.
- [ ] Секції **You may be interested in** + **Join our newsletter**.
- [ ] Сторінка **Tour Gallery** (таби, лайтбокс/сітка фото, повернення на тур).

### 5. [x] Tour Guides (`/guides/`, `/guides/<slug>/`)
- [ ] Каталог гідів: картки з аватарами (`avatar-01..24.jpg`), досвідом, мовами, рейтингом, ставкою.
- [ ] Секції **Discover more** + **Join our newsletter**.
- [ ] Профіль гіда: біографія, тури гіда, форма прямого запиту (`GuideInquiry`).

### 6. [x] Custom Tour Builder (`/build-tour/` — `templates/custom_tours/builder.html`)
- [ ] Плейсхолдери `Select destination city...` та `Select transport...` замість автозаповнених значень.
- [ ] Коректні **Activities** та **Amenities** (без `[object Object]`), живий серверний прорахунок бюджету праворуч.
- [ ] Сторінка підтвердження заявки (`submitted.html`).

### 7. [x] Confirm & Pay + Complete (`/bookings/...`)
- [ ] Прогрес-бар від даних бронювання та вибору гіда до демо-підтвердження; порядок не повинен дозволяти непомітну зміну виданого ваучера.
- [ ] **Step 1 (Confirm):** форма даних мандрівника + підсумок ціни справа (підхоплює дати/гостей/промокод із aside).
- [ ] **Step 2 (Demo payment):** явне повідомлення про симуляцію та підсумок; без полів картки, реального PayPal чи заяви про отримання грошей.
- [ ] **Tour guide:** вибір доступного гіда або пропуск до демо-підтвердження; виданий ваучер та лист мають відповідати остаточному вибору.
- [ ] **Complete:** 2-колонкова картка `Thank you! Your order has been received` + фото туру + кнопки `Your trip`, `Download PDF Voucher`, `Chat with your tour guide`.

### 8. [x] Message Center (`/bookings/messages/`)
- [ ] Зліва: список бронювань користувача (з фото, датою, кількістю гостей).
- [ ] Справа: заголовок бронювання, бульбашки повідомлень (сині справа / сірі зліва), поле `Enter something...` + `Send`.

### 9. [x] Auth & Traveler Cabinet (`/accounts/login/`, `/register/`, `/profile/`, `/settings/`, `/tours/wishlist/`)
- [ ] Split-screen **Login** (`woman-cap.png`) та **Register** (`man-cup.png`) — `100vh`, без скролу, адаптив `<= 600px`.
- [ ] **Profile:** сайдбар з аватаром (дефолт — лого Naviora на `#f1f3f5`), `My Wishlist`, `Edit Settings`, `Change Password`, `Logout` (перенесено з хедера); справа — `My Bookings` (з PDF-ваучером і `Rate this tour`) та `My Custom Tour Requests`.
- [ ] **Settings:** завантаження власного аватара, редагування профілю, GDPR-видалення акаунта.
- [ ] **Wishlist:** картки `.tourcard` 1-в-1 + миттєве видалення/оновлення лічильника в хедері.

### 10. [x] Blog, About, Contact & 404 (`/blog/`, `/about/`, `/contact/`, `404.html`)
- [ ] **Blog List & Detail:** картки статей, типографіка статті, повернення до блогу.
- [ ] **About:** брендовий контент, статистика, CTA.
- [ ] **Contact:** форма зворотного зв'язку з менеджером + контакти.
- [ ] **404 Page:** стилізована сторінка помилки в стилі Naviora з кнопкою повернення на головну.
