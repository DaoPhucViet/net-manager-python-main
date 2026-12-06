# Huong dan chay va su dung phan mem

Tai lieu nay danh cho stack dang chay bang:

```powershell
python run_server.py
python run_client.py
```

## 1. Cai moi truong Python

Tu thu muc goc `BTL_PY`:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Neu chay rieng Client tren may tram va khong can Server code:

```powershell
python -m pip install -r requirements_client.txt
```

Kiem tra PyQt6:

```powershell
python -c "import PyQt6; print('PyQt6 OK')"
```

Neu bao `ModuleNotFoundError: No module named 'PyQt6'`, cai lai dependency:

```powershell
python -m pip install PyQt6
```

## 2. Kiem tra database

Neu dung Docker SQL Server, chay theo [docker-first-run.md](docker-first-run.md) truoc.

Sau khi cau hinh `server/config/.env`, kiem tra ket noi:

```powershell
python -c "from server.database.db import test_connection; print(test_connection())"
```

Ket qua mong doi:

```text
True
```

Neu tra ve `False`, kiem tra lai `DB_DSN`, `DB_SERVER`, `DB_NAME`, ODBC Driver va SQL Server service/container.

## 3. Chay Server

Terminal 1:

```powershell
python run_server.py
```

Server se bind TCP socket tren `0.0.0.0:9999` mac dinh. Man hinh log can co cac dong tuong tu:

```text
GAME CAFE MANAGER - SERVER DASHBOARD
Socket bind: 0.0.0.0:9999
Database connected successfully
```

Neu muon doi port:

```powershell
python run_server.py --host 0.0.0.0 --port 9999
```

## 4. Chay Client

Terminal 2, neu Client cung may Server:

```powershell
python run_client.py --server-host 127.0.0.1 --server-port 9999 --computer-id 6 --computer-name PC01
```

Neu Client tren may khac qua Radmin VPN:

```powershell
python run_client.py --server-host <IP_RADMIN_SERVER> --server-port 9999 --computer-id <MAMAY> --computer-name <TENMAY>
```

Vi du:

```powershell
python run_client.py --server-host 26.139.136.59 --server-port 9999 --computer-id 6 --computer-name PC01
```

## 5. Dang nhap va test chuc nang

Tai khoan test neu database co san user nay:

```text
User: nvminh461
Pass: 123456
```

Luong smoke test:

1. Mo Server truoc, dam bao dashboard hien va DB connected.
2. Mo Client voi dung `computer-id`/`computer-name`.
3. Dang nhap bang user/pass.
4. Sau khi dang nhap thanh cong, Server Dashboard can cap nhat may tram/phien dang choi.
5. Mo chuc nang dat mon, chon mon co ton kho trong bang `DICHVU`, submit don.
6. Kiem tra Server Dashboard cap nhat don dich vu, chi tiet don va log he thong.
7. Bam ho tro/chat tu Client, kiem tra Server log nhan message.
8. Bam logout, kiem tra Client ve man hinh chua dang nhap va Server ket thuc phien.

## 6. Cac bang DB can co data

De test day du, database can co it nhat:

- `KHACHHANG`: tai khoan khach hang dang nhap.
- `MAYTRAM`: may client, vi du `MAMAY=6`, `TENMAY=PC01`.
- `PHIENCHOI`: app tu tao khi login thanh cong.
- `DICHVU`: mon/dich vu co `MADICHVU`, ten, gia, ton kho.
- `DONDICHVU`, `CHITIETDONDICHVU`: app tu tao khi dat mon.
- `NHATKYHETHONG`: app ghi log login/order/support/logout.

## 7. Xu ly loi nhanh

`ModuleNotFoundError: No module named 'PyQt6'`

```powershell
python -m pip install -r requirements.txt
```

`Login failed: Ten dang nhap hoac mat khau khong dung`

- Kiem tra user co trong `KHACHHANG`.
- Kiem tra mat khau trong DB dung voi tai khoan test.
- Neu mat khau da hash bcrypt, app se check bcrypt; neu plain text, app se so sanh plain text.

`Login failed: Tao phien that bai`

- Kiem tra `MAYTRAM.MAMAY` co ton tai va dung voi `--computer-id`.
- Kiem tra schema `PHIENCHOI` dung voi script/migrations moi.
- Kiem tra log SQL Server de biet cot nao thieu hoac sai kieu du lieu.

Client khong ket noi duoc Server

- Server phai chay truoc Client.
- Server nen bind `0.0.0.0`, khong bind localhost.
- Client cung may moi dung `127.0.0.1`.
- Client may khac phai dung IP Radmin VPN/LAN cua Server.
- Firewall Windows phai cho phep port `9999`.

Dat mon khong thanh cong

- Kiem tra Client da login va co `session_id`.
- Kiem tra bang `DICHVU` co mon dang active va con ton kho.
- Kiem tra log Server de xem loi het hang, thieu session hay sai payload.

