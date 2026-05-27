# Лабораторная работа: Docker на Ubuntu Server 24.04 в Oracle VirtualBox

## Flask + PostgreSQL + Docker Compose + pgAdmin

Эта лабораторная работа показывает полный практический путь от чистой Ubuntu Server VM до работающего контейнерного приложения. Студент создаёт Flask-приложение, подключает его к PostgreSQL, запускает сервисы через Docker Compose, проверяет результат через `curl`, браузер и pgAdmin, а затем учится решать типовые ошибки.

---

## 1. Цель работы

После выполнения работы студент сможет:

1. Настроить сетевой доступ к Ubuntu Server в Oracle VirtualBox.
2. Установить Docker Engine и Docker Compose plugin на Ubuntu Server.
3. Создать простое Flask-приложение.
4. Подключить Flask к PostgreSQL внутри Docker-сети.
5. Запустить Flask, PostgreSQL и pgAdmin через `docker compose`.
6. Проверить работу приложения через `curl`, браузер, PostgreSQL CLI и pgAdmin.
7. Найти и исправить типовые ошибки портов, контейнеров, volumes и сетевых подключений.

---

## 2. Что будет создано

Проект состоит из 3 сервисов:

| Сервис | Назначение | Внешний порт |
|---|---|---:|
| `web` | Flask-приложение | `8000` |
| `db` | PostgreSQL database | `5432` |
| `pgadmin` | Web UI для PostgreSQL | `5050` |

Главные endpoints приложения:

| Route | Назначение |
|---|---|
| `/` | Главная HTML-страница |
| `/health` | Проверка Flask и подключения к PostgreSQL |
| `/visits` | Добавляет визит в PostgreSQL и показывает последние 10 записей |
| `/visits/count` | Показывает общее количество визитов |

---

## 3. Итоговая структура проекта

```text
docker-flask-postgres-lab/
├── app.py
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
├── .env.example
├── .gitignore
├── .dockerignore
└── README.md
```

Важно: настоящий файл `.env` нужен только локально. Его нельзя публиковать на GitHub.

---

## 4. Краткие понятия

**Docker image**  шаблон для создания контейнера. В этой работе image содержит Python, Flask, зависимости и файл `app.py`.

**Docker container**  запущенный экземпляр image.

**Dockerfile**  инструкция для сборки image.

**Docker Compose**  инструмент для описания и запуска нескольких связанных сервисов через один YAML-файл.

**Volume**  постоянное хранилище данных контейнера. Здесь volume `postgres_data` хранит данные PostgreSQL даже после остановки контейнеров.

**Docker network**  внутренняя сеть, через которую контейнеры обращаются друг к другу по имени сервиса. Поэтому Flask подключается к PostgreSQL через host `db`, а не через `localhost`.

---

## 5. Предварительные требования

Нужно иметь:

- Oracle VirtualBox.
- Ubuntu Server 24.04 VM.
- Доступ к терминалу Ubuntu.
- Интернет внутри Ubuntu Server через NAT adapter.
- Host-Only adapter для доступа к VM с Windows PC или другой VM.

---

## 6. Настройка VirtualBox Host-Only Adapter

Ubuntu Server должен иметь 2 сетевых адаптера:

| Adapter | Режим | Назначение |
|---|---|---|
| Adapter 1 | NAT | Интернет внутри Ubuntu Server |
| Adapter 2 | Host-Only Adapter | Доступ к Ubuntu Server с Windows PC или другой VM |

После настройки приложение будет доступно так:

```text
http://UBUNTU_HOST_ONLY_IP:8000
http://UBUNTU_HOST_ONLY_IP:5050
```

### 6.1. Создайте Host-Only сеть

В Oracle VirtualBox Manager откройте:

```text
Tools → Network → Host-only Networks
```

Рекомендуемые параметры:

```text
IPv4 Address: 192.168.56.1
IPv4 Network Mask: 255.255.255.0
DHCP Server: Enabled
Lower Address Bound: 192.168.56.101
Upper Address Bound: 192.168.56.254
```

### 6.2. Подключите Ubuntu VM

Выключите Ubuntu Server VM и откройте:

```text
Ubuntu VM → Settings → Network
```

Настройте:

```text
Adapter 1: NAT
Adapter 2: Host-only Adapter
```

### 6.3. Проверьте IP в Ubuntu

```bash
ip -br addr
```

Пример:

```text
enp0s3   UP   10.0.2.15/24
enp0s8   UP   192.168.56.101/24
```

Запомните Host-Only IP. Далее он называется `UBUNTU_HOST_ONLY_IP`.

### 6.4. Если Host-Only IP не появился

Найдите имя интерфейса:

```bash
ip -br link
```

Попробуйте получить IP через DHCP:

```bash
sudo apt-get update
sudo apt-get install -y isc-dhcp-client
sudo ip link set enp0s8 up
sudo dhclient enp0s8
ip -br addr
```

Если ваш интерфейс называется не `enp0s8`, замените имя на реальное.

---

## 7. Чистая установка Docker Engine

### 7.1. Удалите старые конфликтующие пакеты
```bash
sudo systemctl stop docker
sudo docker stop $(sudo docker ps -aq) 2>/dev/null || true
sudo docker rm -f $(sudo docker ps -aq) 2>/dev/null || true
sudo docker rmi -f $(sudo docker images -aq) 2>/dev/null || true
sudo docker volume rm $(sudo docker volume ls -q) 2>/dev/null || true


sudo apt-get remove -y \
    docker.io docker-doc docker-compose docker-compose-v2 \
    podman-docker containerd runc


sudo apt-get purge -y \
    docker-ce docker-ce-cli containerd.io \
    docker-buildx-plugin docker-compose-plugin \
    docker-ce-rootless-extras


sudo apt-get purge -y docker*

sudo groupdel docker 2>/dev/null || true
sudo rm -f /etc/apt/sources.list.d/docker.list
sudo rm -f /etc/apt/keyrings/docker.asc

sudo docker rmi -f flask-app:dev
sudo docker rmi -f flask-app:latest

for pkg in docker.io docker-doc docker-compose docker-compose-v2 podman-docker containerd runc; do
  sudo apt-get remove -y "$pkg" || true
done
```

### 7.2. Установите зависимости

```bash
sudo apt-get autoremove -y
sudo apt-get autoclean
sudo apt-get update
sudo apt-get upgrade -y
sudo apt-get install -y ca-certificates curl gnupg
```

### 7.3. Добавьте официальный GPG-ключ Docker

```bash
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
```

### 7.4. Добавьте официальный Docker repository

```bash
echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu \
  $(. /etc/os-release && echo "${UBUNTU_CODENAME:-$VERSION_CODENAME}") stable" | \
  sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
```

### 7.5. Установите Docker Engine и Compose plugin

```bash
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
```

Проверьте установку:

```bash
docker --version
docker compose version
sudo docker run hello-world
```

### 7.6. Запуск Docker без `sudo`

```bash
sudo usermod -aG docker $USER
newgrp docker
docker run hello-world
sudo docker images
```

Если команда не работает без `sudo`, выйдите из системы и войдите снова.

---

## 8. Создание проекта

```bash
cd ~
mkdir docker-flask-postgres-lab
cd docker-flask-postgres-lab
```

Создайте файлы проекта:

```bash
touch app.py requirements.txt Dockerfile docker-compose.yml .env.example .gitignore .dockerignore README.md
ls -la
```

Скопируйте содержимое файлов из этого репозитория.

---

## 9. Настройка переменных окружения

Скопируйте пример окружения:

```bash
cp .env.example .env
```

Откройте `.env` и при желании измените пароли:

```bash
nano .env
```

Минимальный пример:

```env
POSTGRES_DB=labdb
POSTGRES_USER=labuser
POSTGRES_PASSWORD=change_me_lab_password

DB_HOST=db
DB_PORT=5432
DB_NAME=labdb
DB_USER=labuser
DB_PASSWORD=change_me_lab_password

PGADMIN_DEFAULT_EMAIL=admin@example.com
PGADMIN_DEFAULT_PASSWORD=change_me_pgadmin_password
```

Важно: `.env` не публикуется на GitHub. Для публикации используется только `.env.example`.

---

## 10. Проверка перед запуском

```bash
ls -la
python3 -m py_compile app.py
docker compose config
```

Если эти команды прошли без ошибок, можно запускать проект.

---

## 11. Запуск проекта

```bash
docker compose up -d --build
```

Проверьте контейнеры:

```bash
docker compose ps
docker ps
```

Ожидаемые контейнеры:

```text
flask_web
postgres_db
pgadmin_web
```

---

## 12. Проверка Flask через curl

```bash
curl http://localhost:8000
curl http://localhost:8000/health
curl http://localhost:8000/visits
curl http://localhost:8000/visits/count
```

Ожидаемый ответ для `/health`:

```json
{"status":"ok","database":"connected"}
```

Ожидаемый ответ для `/visits` содержит:

```json
"status": "success"
```

---

## 13. Проверка из Windows PC или другой VM

Узнайте Host-Only IP в Ubuntu:

```bash
ip -br addr
```

Откройте в браузере:

```text
http://UBUNTU_HOST_ONLY_IP:8000
http://UBUNTU_HOST_ONLY_IP:8000/health
http://UBUNTU_HOST_ONLY_IP:8000/visits
http://UBUNTU_HOST_ONLY_IP:5050
```

Если браузер не открывает страницу, проверьте firewall:

```bash
sudo ufw status
sudo ufw allow 8000/tcp
sudo ufw allow 5050/tcp
```

---

## 14. Проверка PostgreSQL через терминал

```bash
docker exec -it postgres_db psql -U labuser -d labdb
```

Внутри PostgreSQL выполните:

```sql
\dt
SELECT * FROM visits;
SELECT COUNT(*) FROM visits;
\q
```

---

## 15. Проверка через pgAdmin

Откройте:

```text
http://UBUNTU_HOST_ONLY_IP:5050
```

Войдите:

```text
Email: admin@example.com
Password: значение PGADMIN_DEFAULT_PASSWORD из .env
```

Добавьте сервер:

```text
Name: Docker PostgreSQL Lab
Host name/address: db
Port: 5432
Maintenance database: labdb
Username: labuser
Password: значение DB_PASSWORD из .env
```

Путь к таблице:

```text
Servers → Docker PostgreSQL Lab → Databases → labdb → Schemas → public → Tables → visits → View/Edit Data → All Rows
```

---

## 16. Полезные Docker-команды

| Задача | Команда |
|---|---|
| Показать контейнеры проекта | `docker compose ps` |
| Показать все контейнеры | `docker ps -a` |
| Показать images | `docker images` |
| Логи всех сервисов | `docker compose logs` |
| Логи Flask | `docker compose logs web` |
| Логи в реальном времени | `docker compose logs -f` |
| Войти в Flask container | `docker exec -it flask_web sh` |
| Войти в PostgreSQL | `docker exec -it postgres_db psql -U labuser -d labdb` |
| Остановить проект | `docker compose down` |
| Остановить и удалить данные PostgreSQL | `docker compose down -v` |
| Пересобрать Flask image | `docker compose build web` |
| Пересобрать без cache | `docker compose build --no-cache web` |

---

## 17. После изменения `app.py`

Если вы изменили код, пересоберите image и пересоздайте контейнер:

```bash
docker compose build web
docker compose up -d
```

Проверьте результат:

```bash
curl http://localhost:8000/health
curl http://localhost:8000/visits
```

Если браузер показывает старую страницу, нажмите `Ctrl + F5`.

---

## 18. Типовые ошибки и решения

### Ошибка: порт уже занят

Проверьте порты:

```bash
sudo ss -tulpen | grep ':8000'
sudo ss -tulpen | grep ':5050'
sudo ss -tulpen | grep ':5432'
```

Решение: измените внешний порт в `docker-compose.yml`.

Пример для Flask:

```yaml
ports:
  - "8001:8000"
```

После изменения:

```bash
docker compose down
docker compose up -d --build
```

### Ошибка: Flask не подключается к PostgreSQL

Проверьте, что `DB_HOST=db`, а не `localhost`.

Проверьте состояние контейнеров:

```bash
docker compose ps
docker compose logs db
docker compose logs web
```

### Ошибка: pgAdmin не подключается к базе

В pgAdmin используйте:

```text
Host name/address: db
Port: 5432
Username: labuser
Password: значение DB_PASSWORD из .env
```

Не используйте `localhost` внутри pgAdmin, потому что pgAdmin работает в отдельном контейнере.

### Ошибка: нужно начать с чистой базы

```bash
docker compose down -v
docker compose up -d --build
```

Внимание: `-v` удаляет volume `postgres_data` и все данные PostgreSQL.

---

## 19. Финальная проверка перед сдачей

### Фаза 1. Файлы и конфигурация

```bash
ls -la
python3 -m py_compile app.py
cp .env.example .env
docker compose config
```

### Фаза 2. Локальная проверка

```bash
docker compose up -d --build
docker compose ps
curl http://localhost:8000/health
curl http://localhost:8000/visits
curl http://localhost:8000/visits/count
docker exec -it postgres_db psql -U labuser -d labdb -c "SELECT * FROM visits;"
```

### Фаза 3. Внешний доступ

Откройте из Windows PC или другой VM:

```text
http://UBUNTU_HOST_ONLY_IP:8000
http://UBUNTU_HOST_ONLY_IP:5050
```

Если все 3 фазы прошли успешно:

```text
Status: READY
```

---

## 20. Что загрузить на GitHub

Публиковать можно:

```text
app.py
requirements.txt
Dockerfile
docker-compose.yml
.env.example
.gitignore
.dockerignore
README.md
```

Не публиковать:

```text
.env
__pycache__/
venv/
.venv/
```

---

## 21. Дополнительные задания для студентов

1. Добавьте endpoint `/students/add/<name>`.
2. Добавьте таблицу `students`.
3. Добавьте страницу `/students` для вывода всех студентов.
4. Измените внешний порт Flask с `8000` на `8001`.
5. Сделайте screenshots: `docker compose ps`, `curl /visits`, pgAdmin table `visits`.

---

## 22. Опционально: перенос проекта с Windows через SCP

Установите SSH-server в Ubuntu:

```bash
sudo apt-get update
sudo apt-get install -y openssh-server
sudo systemctl enable --now ssh
```

Узнайте IP Ubuntu:

```bash
ip -br addr
```

На Windows откройте PowerShell в папке проекта:

```powershell
cd C:\Users\Student\docker-flask-postgres-lab
```

Передайте файлы в Ubuntu:

```powershell
scp -r . student@192.168.56.101:/home/student/docker-flask-postgres-lab
```

На Ubuntu выполните:

```bash
cd ~/docker-flask-postgres-lab
cp .env.example .env
docker compose up -d --build
```

---

## 23. Источники

- Docker Engine for Ubuntu: https://docs.docker.com/engine/install/ubuntu/
- Docker Compose: https://docs.docker.com/compose/
- Docker Compose CLI `up`: https://docs.docker.com/reference/cli/docker/compose/up/
- Dockerfile reference: https://docs.docker.com/reference/dockerfile/
- Oracle VirtualBox networking: https://www.virtualbox.org/manual/ch06.html
- Netplan examples: https://netplan.readthedocs.io/en/stable/examples/
- PostgreSQL Docker image: https://hub.docker.com/_/postgres
- pgAdmin container deployment: https://www.pgadmin.org/docs/pgadmin4/latest/container_deployment.html
- SCP manual: https://man7.org/linux/man-pages/man1/scp.1.html

---

## 24. Итог

Студент прошёл полный практический цикл:

1. Настроил сеть VirtualBox.
2. Установил Docker.
3. Создал Flask-приложение.
4. Подготовил Dockerfile.
5. Запустил Flask, PostgreSQL и pgAdmin через Docker Compose.
6. Проверил приложение через `curl`, браузер, PostgreSQL CLI и pgAdmin.
7. Научился решать основные проблемы запуска.

Лабораторная работа готова к публикации как учебный GitHub repository.

___
![Flask Docker](images/flask.png)
![Visit](images/flask2.png)
![PgAdmin](images/pgadmin.png)
![Postgres db](images/pgadmin2.png)
