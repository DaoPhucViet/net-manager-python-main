# Setup env cho Server va Client

Server va Client doc cau hinh theo thu tu: tham so command line, bien moi truong, file `.env`, sau do moi den gia tri mac dinh trong code.

## 1. Server env

Tao file env rieng cho Server:

```powershell
Copy-Item server\config\.env.example server\config\.env
notepad server\config\.env
```

Mau cau hinh khi dung SQL Server local bang Windows Authentication:

```env
SERVER_BIND_HOST=0.0.0.0
SERVER_PORT=9999
SERVER_HOST=<IP_RADMIN_SERVER>
SERVER_RADMIN_IP=<IP_RADMIN_SERVER>

DB_DSN=
DB_SERVER=<TEN_MAY_SQL_HOAC_HOST_SQL>
DB_NAME=QUANLYQUANGAME
DB_DRIVER=ODBC Driver 17 for SQL Server

OPENAI_API_KEY=
AI_SUMMARY_ENABLED=false
```

Mau cau hinh khi dung SQL Server container:

```env
SERVER_BIND_HOST=0.0.0.0
SERVER_PORT=9999
SERVER_HOST=<IP_RADMIN_SERVER>
SERVER_RADMIN_IP=<IP_RADMIN_SERVER>

DB_DSN=DRIVER={ODBC Driver 17 for SQL Server};SERVER=127.0.0.1,1433;DATABASE=QUANLYQUANGAME;UID=sa;PWD=<MSSQL_SA_PASSWORD>;TrustServerCertificate=yes;
DB_NAME=QUANLYQUANGAME
DB_DRIVER=ODBC Driver 17 for SQL Server

OPENAI_API_KEY=
AI_SUMMARY_ENABLED=false
```

Ghi chu:

- `SERVER_BIND_HOST` nen la `0.0.0.0` de Client may khac ket noi duoc.
- `SERVER_HOST`/`SERVER_RADMIN_IP` la IP ma Client nhap vao, thuong la IP Radmin VPN cua may Server.
- Neu `DB_DSN` co gia tri, app se uu tien connection string nay thay vi ghep `DB_SERVER`/`DB_NAME`.
- Neu dung ODBC Driver 18, them `Encrypt=yes;TrustServerCertificate=yes;` vao `DB_DSN`.

Kiem tra Server doc DB duoc:

```powershell
python -c "from server.database.db import test_connection; print(test_connection())"
```

## 2. Client env

Tao file env rieng cho Client:

```powershell
Copy-Item client\config\.env.example client\config\.env
notepad client\config\.env
```

Mau cau hinh Client cung may Server:

```env
CLIENT_SERVER_HOST=127.0.0.1
CLIENT_SERVER_PORT=9999

COMPUTER_ID=6
COMPUTER_NAME=PC01
```

Mau cau hinh Client tren may tram/Radmin VPN:

```env
CLIENT_SERVER_HOST=<IP_RADMIN_SERVER>
CLIENT_SERVER_PORT=9999

COMPUTER_ID=<MAMAY_TRONG_DB>
COMPUTER_NAME=<TENMAY_TRONG_DB>
```

Ghi chu:

- `COMPUTER_ID` nen khop `MAYTRAM.MAMAY` trong database.
- `COMPUTER_NAME` nen khop ten may trong dashboard de de quan ly.
- Khong dung `127.0.0.1` neu Client chay tren may khac Server.
- Tham so command line luon co uu tien cao hon file `.env`.

## 3. Chay khong can file env

Server:

```powershell
python run_server.py --host 0.0.0.0 --port 9999
```

Client cung may:

```powershell
python run_client.py --server-host 127.0.0.1 --server-port 9999 --computer-id 6 --computer-name PC01
```

Client qua Radmin VPN:

```powershell
python run_client.py --server-host <IP_RADMIN_SERVER> --server-port 9999 --computer-id <MAMAY> --computer-name <TENMAY>
```

## 4. Khong commit file env that

Chi commit cac file `.env.example`. Cac file sau co the chua mat khau/IP noi bo, nen khong commit:

- `.env`
- `server/config/.env`
- `client/config/.env`

