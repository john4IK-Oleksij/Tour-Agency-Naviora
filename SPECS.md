# 📜 SPECS: Naviora Travel — Туристичне бюро, каталог турів та конструктор подорожей

> **Технічна специфікація проєкту — ВЕРСІЯ 1.0 (HARDENED)**  
> **Статус:** Комерційний стандарт (чистий Django-проєкт з адмінкою та посиленням безпеки)  
> **Стек:** Python 3.12+, Django 5.2+, DRF, ReportLab Platypus (PDF-ваучери), `uv`, Ruff, PostgreSQL (production / Railway) + Railway Volume (або SQLite для локальної розробки).  
> **Дизайн-система:** Figma `Naviora - Travel Website UI Kit` + перенесення готової верстки з поточного фронтенду.  
> **Поштовий транспорт:** Brevo HTTPS API (production) / Gmail SMTP (`smtp.gmail.com`) з механізмом retry.  
> **Цілі безпеки:** OWASP Top 10 (2024) compliance, IDOR/BOLA mitigation, GDPR-ready, JWT/Session hardening, XSS & Race Condition prevention.

---

## 🎨 Стандарти верстки та Frontend-архітектура (Обов'язковий стандарт)

> [!WARNING]
> **Warning! Сувора заборона на верстку «з голови» та «на око»:**
> - **КАТЕГОРИЧНО ЗАБОРОНЕНО** робити «власну спрощену верстку з голови» або верстати «на око» (приблизні `padding`, `margin`, структура, шрифти).
> - **ЖОДНОЇ верстки «на око»!** Перед тим як створювати або змінювати будь-який компонент чи секцію, агент **ОБОВ'ЯЗКОВО** має:
>   1. Спочатку знайти й прочитати вже готовий зверстаний компонент у `d:\Projects\Naviora\src\components\` (HTML + SCSS + JS) і перенести його **1-в-1**;
>   2. Або зняти точні розміри, відступи, кольори та структуру безпосередньо з Figma через `get_design_context`;
>   3. Після додавання нових полів у модель — одразу оновити імпорт/локальну БД і переконатися, що реальні дані відображаються на сторінці.

1. **Чистий Django + перенесена верстка (без зайвого FLS/WordPress-шару):**
   * Існуючі сторінки (`index`, `tourlist`, `tour`, `tourgallery`) та компоненти (`searchform`, `tourcard`, `headtour`, `destination`, `blogcard`, `commentscard`) переносяться в нативну структуру Django (`templates/` + `static/`).
   * Базовий шаблон `base.html` з винесеними `header.html`, `footer.html`, `messages.html` та підключенням `{% static %}` і `{% url %}`.
2. **Читабельність та семантика:**
   * Чистий семантичний HTML5 без зайвих обгорток, без зовнішніх UI-фреймворків (жодного Bootstrap/Tailwind поверх авторської верстки).
3. **Сувора БЕМ-структура та SCSS-вкладеність (True BEM Nesting):**
   * Вихідні стилі ведуться виключно в незалежній папці `src/scss/` (`src/scss/naviora.scss` + модулі `_variables.scss`, `_auth.scss` тощо) і компілюються в чистий продакшн-файл `static/css/naviora.css`.
   * Кожен логічний блок інкапсулює свої елементи та модифікатори через `&` (`&__container`, `&__item`, `&--active`).
   * Заборонено використання `!important` та inline-стилів `style="..."` у шаблонах.
   * **Сувора відповідність Figma (No Invented UI):** заборонено вигадувати інтерфейс або підміняти оригінальні фото з макета. Кожен екран верстається за Figma (`get_design_context`) із вивантаженням оригінальних зображень у `static/assets/img/`. Якщо в макеті є кілька варіантів сторінки (`Home 1` / `Home 2`, `Blog List 1` / `Blog List 2` тощо) — спочатку узгодити вибір із користувачем.
   * **Мова інтерфейсу сайту:** увесь публічний UI ведеться **англійською мовою** (`LANGUAGE_CODE = "en"`).
4. **Класи для кожного HTML-тегу (No Naked Tags):**
   * Жодних неконтрольованих глобальних стилів по голих тегах (`h1`, `p`, `div`).
5. **Медіа та SVG в HTML:**
   * Фотографії турів, міст, гідів та аватарів розміщуються через семантичний `<img>` (з `alt` та `loading="lazy"`).
   * SVG-іконки підключаються інлайн або через `<img src="...svg">`, без `background-image: url(...)` для контентних карток.
6. **Динамічні взаємодії (Vanilla JS ES Modules):**
   * Пошук турів, фільтри, повзунок бюджету, календар дат, лічильник гостей, додавання в `Wishlist` та **Конструктор власного туру** працюють через `fetch()` до Django/DRF API з коректними станами `loading / error / empty` та без небезпечного `innerHTML` для зовнішніх даних.
7. **Секція «Відгуки» на головній (пунктирна траєкторія з літачком та аватарами):**
   * Зберегти адаптивну інтерактивність: пунктирна лінія з літачком, що огинає фото-аватари користувачів, клік по аватарці синхронізований зі слайдером відгуків.
   * Перед перенесенням оцінити поточну JS-реалізацію (`reviews.js`): якщо можна зробити простіше/легше зі збереженням повної адаптивності — запропонувати варіант, інакше зберегти існуючу реалізацію без втрати функціоналу.
8. **Заборона «стрибання» на hover (No Jump / No `translateY`):**
   * На картках, кнопках і блоках суворо заборонено `transform: translateY(...)` при наведенні.
   * Картка при hover отримує зелену рамку (`border-color: var(--primary)`), підкреслений заголовок, а фото делікатно збільшується (`scale(1.03)`) лише при наведенні на саме зображення.

---

## ⚙️ Правила робочого процесу (Workflow)

1. **Ізоляція від старого шаблону:** вихідні файли в корені `d:\Projects\Naviora` (Vite/FLS) **не змінюємо** — лише копіюємо потрібні HTML, SCSS, JS та медіа в нову робочу папку `d:\Projects\Naviora\Naviora Travel`.
2. **Окремий Git-репозиторій:** уся історія та коміти ведуться виключно всередині `Naviora Travel`, прив'язаного до `https://github.com/john4IK-Oleksij/Tour-Agency-Naviora.git`. Після Ітерації 1 додати опис (description) репозиторію.
3. **Суворий цикл ітерацій (STOP-gate):** кожна ітерація завершується станом **STOP** і перевіркою в терміналі (`manage.py test`, `ruff check .`). Коміт і перехід до наступної ітерації — **лише після підтвердження користувача**.
4. **Нуль статичних/демо-даних у коді та файлах:** жодних захардкоджених паролів, тестових користувачів чи статичних демо-фікстур у репозиторії.

---

## 1. Загальний опис проєкту та комерційні вимоги

**«Naviora Travel»** — це повнофункціональна платформа туристичного бюро, яка поєднує:
- каталог та розширений пошук **готових турів**;
- **конструктор власного туру** (турист сам обирає місто/напрямок, дати, транспорт, активності, зручності та екскурсовода, отримує прорахунок бюджету й оформлює заявку/замовлення);
- каталог і профілі **екскурсоводів (гідів)** із прямим зв'язком;
- **особистий кабінет туриста** (профіль, мої замовлення, обране/Wishlist, налаштування, PDF-ваучер);
- **Django Admin** та кабінети ролей для керування бізнесом.

### Комерційні принципи:
1. **Нульова толерантність до захардкоджених паролів та демо-кредешналів (Zero Hardcoded Credentials):**
   * У коді, міграціях, `.env` чи скриптах КАТЕГОРИЧНО заборонено зберігати паролі, секретні ключі чи облікові записи розробників.
   * Перший адміністратор створюється виключно через `python manage.py createsuperuser`.
   * Тести виконуються виключно в ізольованій тестовій БД (`python manage.py test`).
2. **Безпечні публічні ідентифікатори (Public-ID / `slug-shortuuid`):**
   * Жодних відкритих послідовних числових ID у URL (`/tours/1/`, `/bookings/5/`).
   * URL турів, гідів і статей: `/tours/<slug>-<short_uuid>/`, `/guides/<slug>-<short_uuid>/`.
   * URL замовлень та кастомних заявок: `/bookings/<uuid:public_id>/`.
3. **Сувора валідація на рівні БД та Django:**
   * `CheckConstraint` у СУБД + Django-валідатори (`price > 0`, `rating` 1.0–5.0, `max_guests >= 1`, `available_slots >= 0`, `end_date > start_date`, обмеження форматів фото JPG/PNG/WEBP до 5 МБ).
4. **Хмарне медіасховище (Railway Volume):**
   * Справжнє завантаження фото турів, міст, аватарів гідів та користувачів через `models.ImageField(upload_to=...)` на постійний диск `/app/media`.
5. **Реальна поштова система (Brevo HTTPS API + Gmail SMTP fallback):**
   * Підтвердження бронювання з вкладеним **PDF-ваучером** (ReportLab), сповіщення гіду про новий запит/бронювання, сповіщення менеджеру про заявку на кастомний тур.
6. **GDPR-сумісне видалення акаунта:**
   * Анонімізація персональних даних користувача зі збереженням фінансової історії замовлень (`Booking.user = SET_NULL`).

---

## 2. Модель акторів та ієрархія ролей (RBAC)

```mermaid
flowchart TD
    Admin["1. Власник / Адміністратор (Admin)\n- Створюється через createsuperuser\n- Повний доступ до Django Admin, фінансів, налаштувань\n- Призначає Менеджерів бюро"]
    Manager["2. Менеджер бюро (Travel Manager)\n- Керує каталогом готових турів, локацій і блогом\n- Опрацьовує та підтверджує замовлення і кастомні тури\n- Модерує/блокує гідів (Soft Lock) та розглядає звернення"]
    Guide["3. Екскурсовод / Гід (Tour Guide)\n- Має публічний профіль (мови, міста, досвід, ставка)\n- Прив'язаний до готових турів та доступний у конструкторі\n- Отримує запити туристів на email і бачить свої бронювання\n- При Soft Lock: приховується з вибору, нові бронювання блокуються"]
    Traveler["4. Турист / Клієнт (Traveler)\n- Реєструється самостійно (з опцією розсилки)\n- Шукає та бронює готові тури\n- Збирає власний тур у Конструкторі\n- Керує кабінетом: бронювання, Wishlist, PDF-ваучер, GDPR-видалення"]

    Admin --> Manager
    Manager --> Guide
    Guide --> Traveler
```

---

## 3. Специфікація моделей даних (Чиста архітектура)

### 3.1. Користувачі та Гіди (`accounts`)
* **`User` (кастомна модель `AbstractUser` або `UserProfile`):**
  * `role`: `traveler`, `guide`, `manager`, `admin` (дефолт `traveler`).
  * `phone`: `CharField(max_length=20, blank=True)` — валідований телефон.
  * `avatar`: `ImageField(upload_to="avatars/%Y/%m/", blank=True, null=True)`.
  * `is_subscribed`: `BooleanField(default=False)` — згода на розсилку.
  * `tokens_valid_from`: `DateTimeField(null=True, blank=True)` — відсічка JWT-сесій.
* **`GuideProfile` (тільки для ролі `guide`):**
  * `public_id`: `UUIDField(default=uuid.uuid4, unique=True, editable=False)`.
  * `slug`: `SlugField(max_length=255, unique=True)`.
  * `user`: `OneToOneField(User, on_delete=models.CASCADE, related_name="guide_profile")`.
  * `bio`: Опис досвіду та спеціалізації.
  * `languages`: Список мов (наприклад, JSONField або M2M).
  * `experience_years`: `PositiveSmallIntegerField(default=1)`.
  * `daily_rate`: `DecimalField(max_digits=10, decimal_places=2)` — ставка за день (використовується в Конструкторі турів).
  * `cities`: `ManyToManyField("locations.City", related_name="guides")` — міста, де працює гід.
  * `rating`: `DecimalField(max_digits=3, decimal_places=2, default=5.00)`.
  * `contact_email`: Email для сповіщень (дефолт `user.email`).
  * `is_suspended`: `BooleanField(default=False)` — Soft Lock модерації.
  * `suspension_reason`: Причина блокування.

### 3.2. Географічний довідник (`locations`)
* **`Continent`**: `name`, `slug`.
* **`Country`**: `continent` (FK), `name`, `slug`, `code`.
* **`City`**:
  * `country` (FK), `name`, `slug`.
  * `price_per_night`: `DecimalField(max_digits=10, decimal_places=2)` — базова вартість проживання за ніч (для Конструктора, **не плутати з ціною готового туру!**).
  * `rating`: `DecimalField(max_digits=3, decimal_places=2)`.
  * `transport_options`, `activities`, `amenities`: структуровані довідники (окремі таблиці або JSON із валідацією) для фільтрації та конструктора.
  * `latitude`, `longitude`: координати для карти.
  * `image`: `ImageField(upload_to="cities/%Y/%m/")`.

### 3.3. Готові тури, Галерея, Відгуки та Обране (`tours`)
* **`Tour`**:
  * `public_id`: `UUIDField(default=uuid.uuid4, unique=True, editable=False)`.
  * `slug`: `SlugField(max_length=255, unique=True)` (`title-shortuuid`).
  * `title`, `description`, `country` (FK), `cities` (M2M через проміжну `TourCity` з полем `order`).
  * `guides`: `ManyToManyField(GuideProfile, related_name="tours", blank=True)`.
  * `price`: `DecimalField(max_digits=10, decimal_places=2)` (`CheckConstraint: price > 0`).
  * `duration_days`, `duration_nights`: `PositiveSmallIntegerField`.
  * `max_guests`: `PositiveSmallIntegerField(default=10)`.
  * `available_slots`: `PositiveSmallIntegerField(default=10)` (`CheckConstraint: available_slots >= 0`).
  * `tour_type`: `cultural`, `adventure`, `relax`, `gastro`, `family`, `city_break`.
  * `transport`: `plane`, `train`, `bus`, `car`, `ship`.
  * `includes`, `excludes`, `amenities`, `itinerary` (програма по днях).
  * `rating`: `DecimalField(max_digits=3, decimal_places=2)` (`1.00..5.00`).
  * `main_image`: `ImageField(upload_to="tours/%Y/%m/")`.
  * `is_active`: `BooleanField(default=True)`.
* **`TourImage`**: `tour` (FK), `image`, `caption`, `order`.
* **`TourReview`**: `tour` (FK), `user` (FK), `rating` (1–5), `comment`, `created_at` (унікальність 1 відгук на тур від користувача або після завершеного бронювання).
* **`WishlistItem`**: `user` (FK), `tour` (FK), `created_at` (`UniqueConstraint(user, tour)`).

### 3.4. Конструктор власного туру (`custom_tours`)
* **`CustomTourRequest`**:
  * `public_id`: `UUIDField(default=uuid.uuid4, unique=True, editable=False)`.
  * `user`: `ForeignKey(User, on_delete=models.SET_NULL, null=True)`.
  * `destination_city`: `ForeignKey(City, on_delete=models.PROTECT)`.
  * `start_date`, `end_date`: `DateField` (`CheckConstraint: end_date > start_date`).
  * `adults`, `children`, `infants`: `PositiveSmallIntegerField`.
  * `transport`: обраний тип транспорту.
  * `selected_activities`, `selected_amenities`: обрані опції для цього міста.
  * `preferred_guide`: `ForeignKey(GuideProfile, on_delete=models.SET_NULL, null=True, blank=True)`.
  * `estimated_price`: автоматично розрахована на сервері сума (дні × `city.price_per_night` × гості + опції + ставка гіда).
  * `final_price`: підтверджена менеджером сума (опціонально).
  * `status`: `draft`, `submitted`, `under_review`, `approved`, `booked`, `rejected`.
  * `notes`: побажання туриста.

### 3.5. Бронювання та Замовлення (`bookings`)
* **`Booking`**:
  * `public_id`: `UUIDField(default=uuid.uuid4, unique=True, editable=False)`.
  * `user`: `ForeignKey(User, on_delete=models.SET_NULL, null=True)` (зберігає історію після GDPR-видалення).
  * `booking_type`: `ready_tour` або `custom_tour`.
  * `tour`: `ForeignKey(Tour, on_delete=models.PROTECT, null=True, blank=True)`.
  * `custom_tour`: `OneToOneField(CustomTourRequest, on_delete=models.PROTECT, null=True, blank=True)`.
  * `guide`: `ForeignKey(GuideProfile, on_delete=models.SET_NULL, null=True, blank=True)`.
  * `start_date`: `DateField`.
  * `adults`, `children`, `infants`, `total_guests`: кількість туристів.
  * `traveler_name`, `traveler_email`, `traveler_phone`: знімок контактів на момент замовлення.
  * `payment_method`: `card`, `paypal`, `bank_transfer`, `office_cash`.
  * `payment_status`: `unpaid`, `paid`, `refunded`.
  * `status`: `pending`, `confirmed`, `in_progress`, `completed`, `canceled`.
  * `total_price`: фінальна сума, обчислена **виключно на сервері** всередині `transaction.atomic()`.
  * `created_at`, `updated_at`.

### 3.6. Блог та Комунікація (`blog`, `inquiries`)
* **`Article`**: `public_id`, `slug`, `title`, `excerpt`, `content`, `image`, `author` (FK), `is_published`, `created_at`.
* **`GuideInquiry`**: `guide` (FK), `tour` (FK, optional), `sender_name`, `sender_email`, `message`, `created_at` — миттєва відправка листа гіду через email-підсистему.

---

## 4. Інфраструктура, Медіа та Поштова підсистема

* **Медіафайли (Railway Volume / локально):**
  * `MEDIA_URL = "/media/"`, `MEDIA_ROOT = os.getenv("MEDIA_ROOT", BASE_DIR / "media")`.
  * Валідація завантажень: перевірка MIME-типу та розширення (JPG, PNG, WEBP), макс. 5 МБ.
* **Поштова підсистема:**
  * Production: **Brevo HTTPS API** (порт 443) із fallback на **Gmail SMTP** (`smtp.gmail.com:587`, TLS).
  * Механізм `send_with_retry(max_retries=3)` із логуванням помилок.
  * Сценарії листів:
    1. Туристу: підтвердження бронювання + вкладений **PDF-ваучер** (ReportLab).
    2. Гіду: сповіщення про нове бронювання або запит від туриста (`GuideInquiry`).
    3. Менеджеру: сповіщення про нову заявку з Конструктора турів.

---

## 5. 🔐 Посилення Безпеки (HARDENED SECURITY — OWASP Top 10)

1. **Управління секретами (Zero Hardcoded Credentials):**
   * `SECRET_KEY = env.str("SECRET_KEY")` без дефолтів і fallback-ів. `.env.local` — у `.gitignore`.
2. **Production-Safe DEBUG:**
   * `DEBUG = env.bool("DJANGO_DEBUG", default=False)`.
   * Суворі `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, HSTS (`31536000`), CSP, `nosniff`, `X-Frame-Options: DENY`.
3. **Захист від IDOR / BOLA:**
   * Усі `DetailView` / `ListView` / DRF ViewSets для замовлень, кастомних турів, профілю та Wishlist використовують `LoginRequiredMixin` / `IsAuthenticated` і фільтрують `get_queryset()` за `request.user` (плюс `IsOwnerOrStaff`).
   * Заборона гіду знімати Soft Lock самому з себе (self-protection).
4. **Захист від XSS:**
   * Автоекранування в Django Templates; жодного небезпечного `mark_safe()` без попереднього `escape()`.
   * На фронтенді — безпечна побудова DOM (`textContent`), без вставки неперевіреного JSON у `innerHTML`.
5. **Захист від Race Condition (Атомарне бронювання):**
   * При бронюванні готового туру перевірка `available_slots >= total_guests` та списання місць (`F("available_slots") - total_guests`) виконуються **всередині `transaction.atomic()` із `select_for_update()`**.
   * Фінальна ціна (`total_price`) рахується виключно на сервері за заблокованою ціною туру/локації (ігноруючи будь-які ціни з клієнта).
   * Захист від бронювання заблокованого гіда (`guide.is_suspended == True`).
6. **Email Header Injection Prevention:**
   * `clean_email_subject()` (видалення `\r`, `\n`) та `validate_email()` для всіх отримувачів.
7. **Brute-Force & Rate Limiting:**
   * `RateLimitedLoginView`: максимум 5 невдалих спроб входу за 5 хвилин з одного IP (`HTTP 429` + запис у `django.security`).
   * DRF throttling на API-ендпоінти пошуку, конструктора та форм зворотного зв'язку.
8. **Mass Assignment Protection:**
   * Чіткі `fields` у Django Forms і `read_only_fields` у DRF Serializers (`status`, `total_price`, `is_suspended`, `role`, `rating` не можна підмінити запитом клієнта).
9. **JWT / Session Invalidation:**
   * При зміні пароля оновлюється `tokens_valid_from`, що миттєво анулює старі токени/сесії.
10. **Security Audit Trail (Логування):**
    * Логуються: невдалі входи, спроби IDOR/BOLA, Soft Lock гідів, зміни статусів замовлень, GDPR-видалення акаунтів, помилки відправки email.

---

## 6. GDPR & Видалення акаунта

* Кнопка в особистому кабінеті: *«Видалити мій профіль»* з модальним підтвердженням.
* Акаунт деактивується (`is_active = False`), персональні дані анонімізуються (`username = f"deleted_{uuid}"`, `email = f"anonymized_{uuid}@naviora.local"`, телефон і аватар очищаються, пароль стирається).
* Замовлення (`Booking`) залишаються в базі з `user = None` для бухгалтерської та комерційної звітності.

---

## 7. 🗺️ Поетапний план розробки (20 ітерацій)

> Кожна ітерація завершується перевіркою (`python manage.py test`, `ruff check .`) та комітом.

### Блок 1: Фундамент, Безпека та Перенесення Фронтенду
- [x] **Ітерація 1. Ініціалізація Django-проєкту та інфраструктура безпеки**
  > ⚠️ **Обов'язково перед стартом:** читаємо інструкцію до фронту (читай інструкцію **"Warning!"** на початку документа).
  Створення структури `Naviora Travel` (`uv`, Django, DRF, `django-environ`, `ruff`), налаштування `settings.py` (без хардкоду, `DEBUG=False` дефолт, логування, безпечні заголовки, `MEDIA_ROOT`, `.gitignore`).
- [x] **Ітерація 2. Перенесення верстки та стилів у Django Templates**
  > ⚠️ **Обов'язково перед стартом:** читаємо інструкцію до фронту (читай інструкцію **"Warning!"** на початку документа).
  Перенесення готових стилів (`scss`/`css`), шрифтів, іконок, картинок та базових шаблонів (`base.html`, `header.html`, `footer.html`) із поточного Vite-шаблону. Налаштування чистої збірки `static/css/naviora.css` без FLS/WP-шару.
- [x] **Ітерація 3. Користувачі, ролі (RBAC) та безпечна автентифікація**
  > ⚠️ **Обов'язково перед стартом:** читаємо інструкцію до фронту (читай інструкцію **"Warning!"** на початку документа).
  Моделі `User` і `GuideProfile`, реєстрація (з чекбоксом розсилки), `RateLimitedLoginView` (захист від брутфорсу), вихід, зміна пароля з `tokens_valid_from`, налаштування прав доступу.

### Блок 2: Довідники, Каталог турів та Django Admin
- [x] **Ітерація 4. Географічний довідник (`locations`) та імпорт даних**
  > ⚠️ **Обов'язково перед стартом:** читаємо інструкцію до фронту (читай інструкцію **"Warning!"** на початку документа).
  Моделі `Continent`, `Country`, `City` з `CheckConstraint`. Management-команда для одноразового імпорту географії з наявного `location.json` (без паролів і демо-юзерів) + налаштування в Django Admin.
- [x] **Ітерація 5. Моделі готових турів (`tours`) та галереї**
  > ⚠️ **Обов'язково перед стартом:** читаємо інструкцію до фронту (читай інструкцію **"Warning!"** на початку документа).
  Моделі `Tour`, `TourCity`, `TourImage`, `slug-shortuuid`, валідатори зображень (JPG/PNG/WEBP, 5 МБ), адмінка з inline-галереєю та маршрутом по містах.
- [x] **Ітерація 6. Головна сторінка та Каталог турів (`index`, `tourlist`)**
  > ⚠️ **Обов'язково перед стартом:** читаємо інструкцію до фронту (читай інструкцію **"Warning!"** на початку документа).
  Підключення перенесених сторінок до реальних даних із БД, пагінація, сортування, SEO-посилання `slug-shortuuid`.
- [x] **Ітерація 7. Сторінка деталей туру та галерея (`tour`, `tourgallery`)**
  > ⚠️ **Обов'язково перед стартом:** читаємо інструкцію до фронту (читай інструкцію **"Warning!"** на початку документа).
  Виведення маршруту по днях (`itinerary`), списку гідів туру, включених/виключених послуг, інтерактивної галереї та карти координат.
- [x] **Ітерація 8. Розумний пошук турів (Backend API + `searchform.js`)**
  > ⚠️ **Обов'язково перед стартом:** читаємо інструкцію до фронту (читай інструкцію **"Warning!"** на початку документа).
  Реалізація `GET /api/v1/tours/` (фільтри за містом у маршруті, транспортом, бюджетом, рейтингом, кількістю гостей) та підключення існуючої форми `searchform.js` замість локальної фільтрації JSON.

### Блок 3: Екскурсоводи (Гіди) та Комунікація
- [x] **Ітерація 9. Каталог і профіль екскурсовода (за Figma)**
  > ⚠️ **Обов'язково перед стартом:** читаємо інструкцію до фронту (читай інструкцію **"Warning!"** на початку документа).
  Верстка та підключення сторінок `Tour guide` і `Tour guide profile`: мови, міста, досвід, рейтинг, тури гіда, статус доступності.
- [x] **Ітерація 10. Прямий зв'язок із гідом (`GuideInquiry`) та Soft Lock**
  > ⚠️ **Обов'язково перед стартом:** читаємо інструкцію до фронту (читай інструкцію **"Warning!"** на початку документа).
  Форма «Запитати гіда» з відправкою на email (захист від Header Injection + retry). Механізм Soft Lock для модерації гідів менеджером із самозахистом.

### Блок 4: Конструктор власного туру (Custom Tour Builder)
- [x] **Ітерація 11. Моделі та серверний калькулятор конструктора (`custom_tours`)**
  > ⚠️ **Обов'язково перед стартом:** читаємо інструкцію до фронту (читай інструкцію **"Warning!"** на початку документа).
  Модель `CustomTourRequest`, API-ендпоінт прорахунку вартості на сервері (`POST /api/v1/custom-tours/estimate/`) за містом, датами, кількістю гостей, активностями, зручностями та обраним гідом.
- [x] **Ітерація 12. Інтерфейс Конструктора власного туру**
  > ⚠️ **Обов'язково перед стартом:** читаємо інструкцію до фронту (читай інструкцію **"Warning!"** на початку документа).
  Покроковий інтерактивний UI у стилі Figma Design System: вибір напрямку → дати та гості → транспорт, активності й зручності → вибір доступного гіда в цьому місті → живий прорахунок → відправка заявки / перехід до бронювання.

### Блок 5: Бронювання, Оплата та PDF-ваучери
- [x] **Ітерація 13. Атомарне бронювання готових і кастомних турів (`bookings`)**
  > ⚠️ **Обов'язково перед стартом:** читаємо інструкцію до фронту (читай інструкцію **"Warning!"** на початку документа).
  Модель `Booking`, `Checkout - Confirm` (за Figma), атомарне списання `available_slots` через `select_for_update()`, серверний перерахунок ціни, захист від заблокованих гідів.
- [x] **Ітерація 14. Етап оплати та підтвердження (`Pay`, `Complete`)**
  > ⚠️ **Обов'язково перед стартом:** читаємо інструкцію до фронту (читай інструкцію **"Warning!"** на початку документа).
  Сторінки оплати (картка / PayPal / банківський переказ — тестовий шлюз або інтеграція) та сторінка успішного бронювання `Complete` із номером `public_id`.
- [x] **Ітерація 15. Генерація PDF-ваучера (ReportLab) та Email-сповіщення**
  > ⚠️ **Обов'язково перед стартом:** читаємо інструкцію до фронту (читай інструкцію **"Warning!"** на початку документа).
  Генерація брендованого PDF-ваучера туриста (маршрут, дати, гід, контакти, сума) + налаштування Brevo HTTPS API / Gmail SMTP з відправкою ваучера на пошту.

### Блок 6: Особистий кабінет, Відгуки, Блог та GDPR
- [x] **Ітерація 16. Особистий кабінет туриста (`User profile`, `Settings`)**
  > ⚠️ **Обов'язково перед стартом:** читаємо інструкцію до фронту (читай інструкцію **"Warning!"** на початку документа).
  Перегляд та редагування профілю, завантаження аватара, історія бронювань і кастомних заявок, завантаження PDF-ваучера, суворий захист від IDOR.
- [x] **Ітерація 17. Обране (`Wishlist`) та Відгуки (`TourReview`)**
  > ⚠️ **Обов'язково перед стартом:** читаємо інструкцію до фронту (читай інструкцію **"Warning!"** на початку документа).
  Додавання/видалення турів у Wishlist через API, сторінка `Wishlist` (за Figma), система відгуків і автоматичний перерахунок рейтингу туру.
- [x] **Ітерація 18. Блог, Інфо-сторінки та GDPR-видалення акаунта**
  > ⚠️ **Обов'язково перед стартом:** читаємо інструкцію до фронту (читай інструкцію **"Warning!"** на початку документа).
  Сторінки `Blog List`, `Blog Detail`, `About us`, `Contact us`, `404` (за Figma). Реалізація GDPR-видалення акаунта з анонімізацією та збереженням фінансової історії.

### Блок 7: API-документація, Тестування та Продакшн
- [x] **Ітерація 19. OpenAPI/Swagger, Django Admin Dashboard та комплексні тести**
  > ⚠️ **Обов'язково перед стартом:** читаємо інструкцію до фронту (читай інструкцію **"Warning!"** на початку документа).
  Документація `/api/v1/docs/` (`drf-spectacular`), кастомізація Django Admin (фільтри, дії, експорт/звіти), написання автотестів (RBAC, IDOR, Race Condition, калькулятор конструктора, GDPR, валідація).
- [x] **Ітерація 20. Фінальний аудит безпеки та деплой (Production Hardening)**
  > ⚠️ **Обов'язково перед стартом:** читаємо інструкцію до фронту (читай інструкцію **"Warning!"** на початку документа).
  Перевірка `ruff check .`, `python manage.py check --deploy`, аудит BEM SCSS (0 `!important`), перевірка змінних середовища, налаштування деплою (Railway / Render + PostgreSQL + Volume).
