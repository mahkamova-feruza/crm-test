# CRM Test

Oddiy CRM test ilovasi: **Flask + SQLite**, to'liq Docker konteynerida ishlaydi.

## Imkoniyatlar

- Bosh sahifa: mijozlar soni, bitimlar, ochiq pipeline va yopilgan summa
- Mijozlar: qo'shish, tahrirlash, o'chirish, qidirish
- Bitimlar: kanban board (bosqichlar bo'yicha), bosqichni bir bosishda o'zgartirish
- SQLite ma'lumotlar bazasi Docker volume'da saqlanadi (`crm_data`)
- Sog'liq tekshiruvi (healthcheck) va avtomatik restart

## Ishga tushirish

```bash
docker compose up -d --build
```

So'ng brauzerda oching:

**http://localhost:8000**

## Foydali buyruqlar

```bash
docker compose ps          # holat va sog'liq tekshiruvi
docker compose logs -f     # loglar
docker compose down        # to'xtatish
docker compose down -v     # to'xtatish va ma'lumotlarni o'chirish
```

## Tuzilma

```
.
├── app/
│   ├── main.py            # Flask ilova va SQLite mantiqi
│   ├── templates/         # Jinja2 shablonlari
│   └── static/style.css   # dizayn
├── Dockerfile
├── docker-compose.yml
└── requirements.txt
```

## Konfiguratsiya

| O'zgaruvchi | Standart      | Tavsif                     |
| ----------- | ------------- | -------------------------- |
| `PORT`      | `8000`        | Ilova porti (konteyner)    |
| `DB_PATH`   | `/data/crm.db`| SQLite fayl yo'li          |
| `SECRET_KEY`| `change-me...`| Flask sessiya kaliti       |
