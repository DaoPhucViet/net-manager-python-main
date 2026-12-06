# Chay Docker lan dau

Repo da co `Dockerfile`, `docker-compose.yml` va `.env.example`. Docker compose dung de dung SQL Server 2022, khoi tao database `QUANLYQUANGAME`, va co the chay service server container.

> Luu y cho ban hien tai: Client `python run_client.py` dang noi voi legacy TCP server tu `python run_server.py`. Service `server` trong Dockerfile hien chay `python -m server.main` theo revamp Socket.IO/headless, nen khi test client TCP thi nen dung Docker cho database, sau do chay `python run_server.py` tren host.

## Yeu cau truoc khi chay

- Docker Desktop da cai va dang chay.
- Docker Desktop dang o che do Linux containers.
- Port `1433` trong may host chua bi dung, hoac sua `MSSQL_PORT` trong `.env`.
- Port `9999` chua bi dung neu muon publish server container.
- Mat khau `MSSQL_SA_PASSWORD` phai du manh: it nhat 8 ky tu, co chu hoa, chu thuong, so va ky tu dac biet.

## 1. Tao file `.env` cho Docker compose

Tu thu muc goc `BTL_PY`:

```powershell
Copy-Item .env.example .env
notepad .env
```

Gia tri mau:

```env
MSSQL_SA_PASSWORD=ChangeMe!Strong#1
MSSQL_PORT=1433
RT_PORT=9999
DB_NAME=QUANLYQUANGAME
OPENAI_API_KEY=
AI_SUMMARY_ENABLED=false
```

Khong commit file `.env` vi co mat khau database.

## 2. Dung SQL Server va khoi tao database

Cach khuyen nghi khi test stack `run_server.py`/`run_client.py`:

```powershell
docker compose up -d --build sqlserver db-init
```

Theo doi qua trinh init DB:

```powershell
docker compose logs -f db-init
```

Kiem tra trang thai:

```powershell
docker compose ps
```

Ket qua mong doi:

- `gamecafe-sqlserver` o trang thai running/healthy.
- `gamecafe-db-init` chay xong va exit code `0`.
- Database `QUANLYQUANGAME` da duoc tao tu `docs/QLQG.sql` va migrations.

## 3. Ket noi app Python host vao SQL Server container

Trong `server/config/.env`, dung connection string SQL auth toi container:

```env
DB_DSN=DRIVER={ODBC Driver 17 for SQL Server};SERVER=127.0.0.1,1433;DATABASE=QUANLYQUANGAME;UID=sa;PWD=<MSSQL_SA_PASSWORD>;TrustServerCertificate=yes;
```

Neu may chi co ODBC Driver 18:

```env
DB_DSN=DRIVER={ODBC Driver 18 for SQL Server};SERVER=127.0.0.1,1433;DATABASE=QUANLYQUANGAME;UID=sa;PWD=<MSSQL_SA_PASSWORD>;Encrypt=yes;TrustServerCertificate=yes;
```

Kiem tra driver da cai:

```powershell
Get-OdbcDriver -Name "*SQL Server*"
```

Kiem tra ket noi DB:

```powershell
python -c "from server.database.db import test_connection; print(test_connection())"
```

Neu in ra `True`, co the chay Server bang Python:

```powershell
python run_server.py
```

## 4. Neu muon chay full compose

Lenh nay chay ca `sqlserver`, `db-init`, `server` container:

```powershell
docker compose up -d --build
```

Xem log:

```powershell
docker compose logs -f server
```

Dung stack:

```powershell
docker compose down
```

Xoa ca volume database de tao lai tu dau:

```powershell
docker compose down -v
```

Chi dung `down -v` khi chap nhan mat toan bo data trong SQL Server container.

## Loi thuong gap

- `password validation failed`: doi `MSSQL_SA_PASSWORD` manh hon.
- Port `1433` bi trung: sua `MSSQL_PORT=1434` trong `.env`, sau do dung `SERVER=127.0.0.1,1434` trong `DB_DSN`.
- `db-init` loi ket noi: cho SQL Server healthy roi chay lai `docker compose up -d db-init`.
- `pyodbc` khong thay driver: cai Microsoft ODBC Driver 17 hoac 18 for SQL Server tren Windows host.

