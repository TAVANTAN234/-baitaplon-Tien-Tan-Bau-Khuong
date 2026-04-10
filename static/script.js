// static/script.js
const API_BASE = 'http://127.0.0.1:5000/api';

// Hàm gọi API
async function callAPI(url, options = {}) {
    try {
        const response = await fetch(url, options);
        if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);
        return await response.json();
    } catch (error) {
        console.error('API call error:', error);
        throw error;
    }
}

// Format tiền VND
function formatCurrency(amount) {
    return new Intl.NumberFormat('vi-VN', { style: 'currency', currency: 'VND' }).format(amount);
}

// Giỏ hàng (localStorage)
function getCart() {
    return JSON.parse(localStorage.getItem('cart')) || [];
}

function saveCart(cart) {
    localStorage.setItem('cart', JSON.stringify(cart));
    updateCartCount();
}

function addToCart(product, quantity = 1) {
    const cart = getCart();
    const existing = cart.find(item => item.MaSP === product.MaSP);
    if (existing) {
        existing.soLuong += quantity;
    } else {
        cart.push({
            MaSP: product.MaSP,
            TenSanPham: product.TenSanPham,
            GiaBan: product.GiaBan,
            HinhAnh: product.HinhAnh,
            soLuong: quantity
        });
    }
    saveCart(cart);
    alert('Đã thêm vào giỏ hàng!');
}

function removeFromCart(maSP) {
    let cart = getCart();
    cart = cart.filter(item => item.MaSP !== maSP);
    saveCart(cart);
    if (window.location.pathname.includes('cart.html')) {
        renderCart(); // nếu đang ở trang giỏ hàng
    }
}

function updateQuantity(maSP, newQuantity) {
    const cart = getCart();
    const item = cart.find(i => i.MaSP === maSP);
    if (item) {
        if (newQuantity <= 0) {
            removeFromCart(maSP);
        } else {
            item.soLuong = newQuantity;
            saveCart(cart);
        }
    }
}

// Cập nhật số lượng trên icon giỏ hàng
function updateCartCount() {
    const cart = getCart();
    const count = cart.reduce((total, item) => total + item.soLuong, 0);
    const cartLink = document.querySelector('.cart a');
    if (cartLink) {
        cartLink.innerHTML = `🛒 Giỏ hàng (${count})`;
    }
}

// Tự động cập nhật số lượng khi trang load
document.addEventListener('DOMContentLoaded', updateCartCount);