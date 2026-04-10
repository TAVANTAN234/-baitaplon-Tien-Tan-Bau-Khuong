import pyodbc
from flask import Flask, jsonify, request, session, send_from_directory
from flask_cors import CORS
from functools import wraps
import hashlib
import traceback

app = Flask(__name__)
app.secret_key = 'your-secret-key-here-change-this'
CORS(app, supports_credentials=True)

connection_string = (
    "Driver={ODBC Driver 17 for SQL Server};"
    "Server=VanTan;"
    "Database=QuanLyGayBia;"
    "Trusted_Connection=yes;"
)

def get_db_connection():
    return pyodbc.connect(connection_string)

def rows_to_dict(cursor, row):
    columns = [column[0] for column in cursor.description]
    return dict(zip(columns, row))

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'error': 'Vui lòng đăng nhập'}), 401
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session or session.get('role') != 'Quản trị':
            return jsonify({'error': 'Không có quyền truy cập'}), 403
        return f(*args, **kwargs)
    return decorated_function

# ------------------- API công khai -------------------
@app.route('/api/sanpham', methods=['GET'])
def lay_san_pham():
    danh_muc = request.args.get('danhmuc')
    conn = get_db_connection()
    cursor = conn.cursor()
    if danh_muc:
        query = "SELECT MaSP, TenSanPham, GiaBan, SoLuongTon, HinhAnh FROM SanPham WHERE MaDanhMuc = ?"
        cursor.execute(query, (danh_muc,))
    else:
        query = "SELECT MaSP, TenSanPham, GiaBan, SoLuongTon, HinhAnh FROM SanPham"
        cursor.execute(query)
    rows = cursor.fetchall()
    results = [rows_to_dict(cursor, row) for row in rows]
    conn.close()
    return jsonify(results)

@app.route('/api/sanpham/<int:ma_sp>', methods=['GET'])
def lay_san_pham_theo_id(ma_sp):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM SanPham WHERE MaSP = ?", (ma_sp,))
    row = cursor.fetchone()
    if row:
        result = rows_to_dict(cursor, row)
        conn.close()
        return jsonify(result)
    conn.close()
    return jsonify({'error': 'Không tìm thấy sản phẩm'}), 404

@app.route('/api/danhmuc', methods=['GET'])
def lay_danh_muc():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT MaDM, TenDanhMuc FROM DanhMuc")
    rows = cursor.fetchall()
    results = [rows_to_dict(cursor, row) for row in rows]
    conn.close()
    return jsonify(results)

@app.route('/api/timkiem', methods=['GET'])
def tim_kiem():
    keyword = request.args.get('q', '')
    conn = get_db_connection()
    cursor = conn.cursor()
    query = "SELECT MaSP, TenSanPham, GiaBan, SoLuongTon, HinhAnh FROM SanPham WHERE TenSanPham LIKE ?"
    cursor.execute(query, ('%' + keyword + '%',))
    rows = cursor.fetchall()
    results = [rows_to_dict(cursor, row) for row in rows]
    conn.close()
    return jsonify(results)

# ------------------- API xác thực (GỘP CHUNG) -------------------
def hash_password(password):
    return hashlib.md5(password.encode('utf-8')).hexdigest()

@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    hashed_pw = hash_password(password)

    print(f"DEBUG: username={username}, hashed_pw={hashed_pw}")

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT MaND, TenDangNhap, HoTen, VaiTro FROM NguoiDung WHERE (TenDangNhap = ? OR Email = ?) AND MatKhauHash = ?",
        (username, username, hashed_pw)
    )
    user = cursor.fetchone()
    conn.close()

    if user:
        session['user_id'] = user[0]
        session['username'] = user[1]
        session['fullname'] = user[2]
        session['role'] = user[3]
        print(f"DEBUG: login success, role={user[3]}")
        return jsonify({
            'success': True,
            'role': user[3],
            'message': 'Đăng nhập thành công'
        })
    else:
        print("DEBUG: login failed, no user found")
        return jsonify({'success': False, 'message': 'Sai tên đăng nhập/email hoặc mật khẩu'}), 401

@app.route('/api/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'success': True})

@app.route('/api/check-auth', methods=['GET'])
def check_auth():
    if 'user_id' in session:
        return jsonify({
            'authenticated': True,
            'user_id': session['user_id'],
            'username': session.get('username'),
            'fullname': session.get('fullname'),
            'role': session.get('role')
        })
    return jsonify({'authenticated': False}), 401

# ------------------- API quản trị sản phẩm -------------------
@app.route('/api/admin/sanpham', methods=['POST'])
@admin_required
def them_san_pham():
    data = request.get_json()
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO SanPham (TenSanPham, GiaBan, SoLuongTon, HinhAnh, MoTaChiTiet, MaDanhMuc) VALUES (?, ?, ?, ?, ?, ?)",
        data['TenSanPham'], data['GiaBan'], data['SoLuongTon'], data.get('HinhAnh'), data.get('MoTaChiTiet'), data.get('MaDanhMuc')
    )
    conn.commit()
    new_id = cursor.execute("SELECT @@IDENTITY AS id").fetchone()[0]
    conn.close()
    return jsonify({'success': True, 'MaSP': new_id})

@app.route('/api/admin/sanpham/<int:ma_sp>', methods=['PUT'])
@admin_required
def sua_san_pham(ma_sp):
    data = request.get_json()
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE SanPham SET TenSanPham=?, GiaBan=?, SoLuongTon=?, HinhAnh=?, MoTaChiTiet=?, MaDanhMuc=? WHERE MaSP=?",
        data['TenSanPham'], data['GiaBan'], data['SoLuongTon'], data.get('HinhAnh'), data.get('MoTaChiTiet'), data.get('MaDanhMuc'), ma_sp
    )
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route('/api/admin/sanpham/<int:ma_sp>', methods=['DELETE'])
@admin_required
def xoa_san_pham(ma_sp):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT COUNT(*) FROM ChiTietDonHang WHERE MaSP = ?", (ma_sp,))
        count = cursor.fetchone()[0]
        if count > 0:
            conn.close()
            return jsonify({'error': f'Không thể xóa sản phẩm vì đã có {count} đơn hàng liên quan.'}), 400
        cursor.execute("DELETE FROM SanPham WHERE MaSP=?", (ma_sp,))
        conn.commit()
        conn.close()
        return jsonify({'success': True})
    except Exception as e:
        conn.rollback()
        conn.close()
        return jsonify({'error': str(e)}), 500

# ------------------- API quản trị danh mục -------------------
@app.route('/api/admin/danhmuc', methods=['POST'])
@admin_required
def them_danh_muc():
    data = request.get_json()
    ten = data.get('TenDanhMuc')
    if not ten:
        return jsonify({'error': 'Tên danh mục không được để trống'}), 400
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO DanhMuc (TenDanhMuc) VALUES (?)", (ten,))
    conn.commit()
    new_id = cursor.execute("SELECT @@IDENTITY").fetchone()[0]
    conn.close()
    return jsonify({'success': True, 'MaDM': new_id})

@app.route('/api/admin/danhmuc/<int:ma_dm>', methods=['PUT'])
@admin_required
def sua_danh_muc(ma_dm):
    data = request.get_json()
    ten = data.get('TenDanhMuc')
    if not ten:
        return jsonify({'error': 'Tên danh mục không được để trống'}), 400
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE DanhMuc SET TenDanhMuc=? WHERE MaDM=?", (ten, ma_dm))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route('/api/admin/danhmuc/<int:ma_dm>', methods=['DELETE'])
@admin_required
def xoa_danh_muc(ma_dm):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM SanPham WHERE MaDanhMuc=?", (ma_dm,))
    count = cursor.fetchone()[0]
    if count > 0:
        conn.close()
        return jsonify({'error': 'Không thể xóa danh mục đang có sản phẩm'}), 400
    cursor.execute("DELETE FROM DanhMuc WHERE MaDM=?", (ma_dm,))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

# ------------------- API quản trị người dùng -------------------
@app.route('/api/admin/nguoidung', methods=['GET'])
@admin_required
def lay_nguoi_dung():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT MaND, TenDangNhap, HoTen, Email, SoDienThoai, DiaChi, VaiTro, ConHoatDong FROM NguoiDung")
    rows = cursor.fetchall()
    results = [rows_to_dict(cursor, row) for row in rows]
    conn.close()
    return jsonify(results)

@app.route('/api/admin/nguoidung/<int:ma_nd>', methods=['GET'])
@admin_required
def lay_nguoi_dung_theo_id(ma_nd):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT MaND, TenDangNhap, HoTen, Email, SoDienThoai, DiaChi, VaiTro, ConHoatDong FROM NguoiDung WHERE MaND=?", (ma_nd,))
    row = cursor.fetchone()
    if row:
        result = rows_to_dict(cursor, row)
        conn.close()
        return jsonify(result)
    conn.close()
    return jsonify({'error': 'Không tìm thấy người dùng'}), 404

@app.route('/api/admin/nguoidung', methods=['POST'])
@admin_required
def them_nguoi_dung():
    data = request.get_json()
    ten_dang_nhap = data.get('TenDangNhap')
    mat_khau = data.get('MatKhau')
    ho_ten = data.get('HoTen')
    email = data.get('Email')
    so_dien_thoai = data.get('SoDienThoai')
    dia_chi = data.get('DiaChi')
    vai_tro = data.get('VaiTro', 'Khách hàng')

    if not ten_dang_nhap or not mat_khau or not ho_ten:
        return jsonify({'error': 'Thiếu thông tin bắt buộc'}), 400

    hashed_pw = hash_password(mat_khau)

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            INSERT INTO NguoiDung (TenDangNhap, MatKhauHash, HoTen, Email, SoDienThoai, DiaChi, VaiTro, ConHoatDong)
            VALUES (?, ?, ?, ?, ?, ?, ?, 1)
        """, (ten_dang_nhap, hashed_pw, ho_ten, email, so_dien_thoai, dia_chi, vai_tro))
        conn.commit()
        new_id = cursor.execute("SELECT @@IDENTITY").fetchone()[0]
        conn.close()
        return jsonify({'success': True, 'MaND': new_id})
    except pyodbc.IntegrityError:
        conn.close()
        return jsonify({'error': 'Tên đăng nhập hoặc email đã tồn tại'}), 400

@app.route('/api/admin/nguoidung/<int:ma_nd>', methods=['PUT'])
@admin_required
def sua_nguoi_dung(ma_nd):
    data = request.get_json()
    ho_ten = data.get('HoTen')
    email = data.get('Email')
    so_dien_thoai = data.get('SoDienThoai')
    dia_chi = data.get('DiaChi')
    vai_tro = data.get('VaiTro')
    con_hoat_dong = data.get('ConHoatDong', 1)

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE NguoiDung SET HoTen=?, Email=?, SoDienThoai=?, DiaChi=?, VaiTro=?, ConHoatDong=?
        WHERE MaND=?
    """, (ho_ten, email, so_dien_thoai, dia_chi, vai_tro, con_hoat_dong, ma_nd))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route('/api/admin/nguoidung/<int:ma_nd>', methods=['DELETE'])
@admin_required
def xoa_nguoi_dung(ma_nd):
    if ma_nd == session['user_id']:
        return jsonify({'error': 'Không thể xóa tài khoản đang đăng nhập'}), 400
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM NguoiDung WHERE MaND=?", (ma_nd,))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

# ------------------- API quản trị đơn hàng -------------------
@app.route('/api/admin/donhang', methods=['GET'])
@admin_required
def lay_don_hang():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT 
            dh.MaDH, 
            dh.NgayDat, 
            dh.TongTien, 
            dh.DiaChiGiaoHang,
            dh.GhiChu,
            dh.PhuongThucThanhToan,
            dh.TrangThai,
            nd.HoTen AS TenKhachHang
        FROM DonHang dh
        LEFT JOIN NguoiDung nd ON dh.MaND = nd.MaND
        ORDER BY dh.NgayDat DESC
    """)
    rows = cursor.fetchall()
    results = [rows_to_dict(cursor, row) for row in rows]
    conn.close()
    return jsonify(results)

@app.route('/api/admin/donhang/<int:ma_dh>', methods=['GET'])
@admin_required
def lay_chi_tiet_don_hang(ma_dh):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT ct.MaCT, ct.MaSP, sp.TenSanPham, ct.SoLuong, ct.DonGia, ct.ThanhTien
        FROM ChiTietDonHang ct
        JOIN SanPham sp ON ct.MaSP = sp.MaSP
        WHERE ct.MaDH = ?
    """, (ma_dh,))
    rows = cursor.fetchall()
    chi_tiet = [rows_to_dict(cursor, row) for row in rows]
    conn.close()
    return jsonify(chi_tiet)

@app.route('/api/admin/donhang/<int:ma_dh>/trangthai', methods=['PUT'])
@admin_required
def cap_nhat_trang_thai_don_hang(ma_dh):
    data = request.get_json()
    trang_thai = data.get('TrangThai')
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE DonHang SET TrangThai=? WHERE MaDH=?", (trang_thai, ma_dh))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

# ------------------- API thống kê -------------------
@app.route('/api/admin/thongke/tongquan', methods=['GET'])
@admin_required
def thong_ke_tong_quan():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM DonHang")
    tong_don = cursor.fetchone()[0]
    cursor.execute("SELECT ISNULL(SUM(TongTien), 0) FROM DonHang WHERE TrangThai = N'Đã giao'")
    tong_doanh_thu = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM SanPham")
    tong_san_pham = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM NguoiDung")
    tong_nguoi_dung = cursor.fetchone()[0]
    conn.close()
    return jsonify({
        'tong_don_hang': tong_don,
        'tong_doanh_thu': tong_doanh_thu,
        'tong_san_pham': tong_san_pham,
        'tong_nguoi_dung': tong_nguoi_dung
    })

@app.route('/api/admin/thongke/doanhthu', methods=['GET'])
@admin_required
def thong_ke_doanh_thu():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT CONVERT(DATE, NgayDat) as Ngay, ISNULL(SUM(TongTien), 0) as DoanhThu
        FROM DonHang
        WHERE TrangThai = N'Đã giao' AND NgayDat >= DATEADD(day, -7, GETDATE())
        GROUP BY CONVERT(DATE, NgayDat)
        ORDER BY Ngay DESC
    """)
    rows = cursor.fetchall()
    doanh_thu = [{'ngay': str(row[0]), 'doanh_thu': row[1]} for row in rows]
    conn.close()
    return jsonify(doanh_thu)

# ------------------- API cài đặt -------------------
@app.route('/api/admin/settings', methods=['GET'])
@admin_required
def lay_cai_dat():
    return jsonify({
        'ten_cua_hang': 'BIDA CUE',
        'email': 'info@bidacue.vn',
        'hotline': '0777.665.888',
        'dia_chi': 'Số 9, Nam Từ Liêm, Hà Nội'
    })

@app.route('/api/admin/settings', methods=['PUT'])
@admin_required
def cap_nhat_cai_dat():
    data = request.get_json()
    return jsonify({'success': True})

# ------------------- API thanh toán -------------------
@app.route('/api/checkout', methods=['POST'])
def checkout():
    data = request.get_json()
    cart = data.get('cart', [])
    if not cart:
        return jsonify({'error': 'Giỏ hàng trống'}), 400

    dia_chi = data.get('diaChi')
    sdt = data.get('sdt')
    phuong_thuc = data.get('phuongThuc', 'COD')
    ghi_chu = data.get('ghiChu', '')
    ma_nd = data.get('maND')

    tong_tien = sum(item['GiaBan'] * item['SoLuong'] for item in cart)

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("BEGIN TRANSACTION")

        cursor.execute("""
            INSERT INTO DonHang (MaND, TongTien, DiaChiGiaoHang, GhiChu, PhuongThucThanhToan, TrangThai)
            VALUES (?, ?, ?, ?, ?, N'Chờ xác nhận')
        """, (ma_nd, tong_tien, dia_chi, ghi_chu, phuong_thuc))
        ma_dh = cursor.execute("SELECT @@IDENTITY").fetchone()[0]

        for item in cart:
            cursor.execute("SELECT SoLuongTon FROM SanPham WHERE MaSP = ?", (item['MaSP'],))
            row = cursor.fetchone()
            if not row or row[0] < item['SoLuong']:
                cursor.execute("ROLLBACK TRANSACTION")
                conn.close()
                return jsonify({'error': f'Sản phẩm {item["MaSP"]} không đủ hàng'}), 400

            cursor.execute("""
                INSERT INTO ChiTietDonHang (MaDH, MaSP, SoLuong, DonGia, ThanhTien)
                VALUES (?, ?, ?, ?, ?)
            """, (ma_dh, item['MaSP'], item['SoLuong'], item['GiaBan'], item['GiaBan'] * item['SoLuong']))

            cursor.execute("UPDATE SanPham SET SoLuongTon = SoLuongTon - ? WHERE MaSP = ?", (item['SoLuong'], item['MaSP']))

        cursor.execute("COMMIT TRANSACTION")
        conn.close()
        return jsonify({'success': True, 'maDH': ma_dh})

    except Exception as e:
        cursor.execute("ROLLBACK TRANSACTION")
        conn.close()
        return jsonify({'error': str(e)}), 500

# ------------------- Phục vụ file tĩnh -------------------
@app.route('/')
def serve_index():
    return send_from_directory('static', 'index.html')

@app.route('/static/<path:path>')
def serve_static(path):
    return send_from_directory('static', path)

if __name__ == '__main__':
    print("Server đang chạy tại http://127.0.0.1:5000")
    app.run(debug=True, port=5000)