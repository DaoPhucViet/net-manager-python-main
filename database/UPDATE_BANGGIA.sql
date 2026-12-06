-- =====================================================
-- UPDATE DATABASE - Thêm cột và dữ liệu mặc định
-- =====================================================

-- 1. Thêm cột TENBANGGIA vào BANGGIA nếu chưa có
IF NOT EXISTS (SELECT * FROM sys.columns WHERE Object_ID = Object_ID('BANGGIA') AND name = 'TENBANGGIA')
BEGIN
    ALTER TABLE BANGGIA ADD TENBANGGIA NVARCHAR(100) NOT NULL DEFAULT N'Giá mặc định';
    PRINT 'Đã thêm cột TENBANGGIA vào BANGGIA';
END
GO

-- 2. Thêm cột LOAIMAY vào PHIENCHOI nếu chưa có
IF NOT EXISTS (SELECT * FROM sys.columns WHERE Object_ID = Object_ID('PHIENCHOI') AND name = 'LOAIMAY')
BEGIN
    ALTER TABLE PHIENCHOI ADD LOAIMAY NVARCHAR(20) NOT NULL DEFAULT N'THƯỜNG';
    PRINT 'Đã thêm cột LOAIMAY vào PHIENCHOI';
END
GO

-- 3. Cập nhật TENBANGGIA cho các bản ghi hiện có nếu NULL
UPDATE BANGGIA SET TENBANGGIA = N'Giá ' + LOAIMAY + N' - ' + LOAINGAY 
WHERE TENBANGGIA IS NULL OR TENBANGGIA = N'Giá mặc định';
GO

-- 4. Thêm dữ liệu mặc định BANGGIA nếu chưa có
IF NOT EXISTS (SELECT * FROM BANGGIA WHERE LOAIMAY = 'THƯỜNG')
BEGIN
    INSERT INTO BANGGIA (TENBANGGIA, LOAIMAY, LOAINGAY, GIOBATDAU, GIOKETTHUC, DONGIAGIO, TRANGTHAI)
    VALUES (N'Máy thường - Giá tiêu chuẩn', N'THƯỜNG', N'TẤT CẢ', '00:00:00', '23:59:59', 9000, N'ÁP DỤNG');
    PRINT 'Đã thêm giá máy THƯỜNG';
END
GO

IF NOT EXISTS (SELECT * FROM BANGGIA WHERE LOAIMAY = 'VIP')
BEGIN
    INSERT INTO BANGGIA (TENBANGGIA, LOAIMAY, LOAINGAY, GIOBATDAU, GIOKETTHUC, DONGIAGIO, TRANGTHAI)
    VALUES (N'Máy VIP - Giá tiêu chuẩn', N'VIP', N'TẤT CẢ', '00:00:00', '23:59:59', 13000, N'ÁP DỤNG');
    PRINT 'Đã thêm giá máy VIP';
END
GO

-- 5. Cập nhật LOAIMAY cho các phiên cũ dựa trên MAYTRAM
UPDATE p SET p.LOAIMAY = m.LOAIMAY
FROM PHIENCHOI p
INNER JOIN MAYTRAM m ON p.MAMAY = m.MAMAY
WHERE p.LOAIMAY IS NULL OR p.LOAIMAY = 'THƯỜNG';
GO

-- 6. Kiểm tra dữ liệu
PRINT '=== BANGGIA ===';
SELECT * FROM BANGGIA;
PRINT '=== PHIENCHOI (5 dòng đầu) ===';
SELECT TOP 5 * FROM PHIENCHOI;
GO

PRINT 'Hoàn tất cập nhật Database!';
GO
