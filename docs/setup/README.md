# Huong dan setup va chay phan mem

Thu muc nay gom cac huong dan thuc hanh de setup moi truong, chay Docker lan dau, cau hinh Server/Client va test luong su dung chinh cua phan mem quan ly quan game.

## Tai lieu trong thu muc

- [docker-first-run.md](docker-first-run.md): chay Docker lan dau, dung SQL Server container va init database.
- [env-server-client.md](env-server-client.md): cach tao va dien file `.env` cho Server va Client.
- [run-and-use.md](run-and-use.md): cach cai dependency, chay Server/Client va su dung cac chuc nang chinh.

## Luong chay khuyen nghi hien tai

Voi stack dang test bang `python run_server.py` va `python run_client.py`, nen chay nhu sau:

1. Dung Docker de dung SQL Server va khoi tao database neu may chua co SQL Server local.
2. Chay Server Dashboard/TCP tren may host bang Python:

   ```powershell
   python run_server.py
   ```

3. Chay Client tren cung may hoac may tram bang Python:

   ```powershell
   python run_client.py --server-host <IP_SERVER> --server-port 9999 --computer-id <MAMAY> --computer-name <TENMAY>
   ```

Neu Client va Server cung may, co the dung `--server-host 127.0.0.1`. Neu Client chay tren may khac/Radmin VPN, phai dung IP Radmin VPN cua may Server, khong dung localhost.

