// ============================================
// Катин Шарик — Main JavaScript
// ============================================

document.addEventListener('DOMContentLoaded', () => {
    initTheme();
    initScrollAnimations();
    initHeader();
    initBurger();
    initCart();
    initQuantity();
    initCartPage();
    initAlerts();
    initFloatingBalloons();
    initSeasonalEffects();
    initLightbox();
});

// === Theme Toggle ===
function initTheme() {
    const saved = localStorage.getItem('theme') || 'dark';
    document.documentElement.setAttribute('data-theme', saved);
    updateThemeIcon();

    const btn = document.getElementById('themeToggle');
    if (!btn) return;

    btn.addEventListener('click', () => {
        const current = document.documentElement.getAttribute('data-theme');
        const next = current === 'dark' ? 'light' : 'dark';

        document.documentElement.setAttribute('data-theme', next);
        localStorage.setItem('theme', next);
        updateThemeIcon();
    });
}

function updateThemeIcon() {
    const btn = document.getElementById('themeToggle');
    if (!btn) return;
    const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
    btn.innerHTML = isDark ? '<i class="fas fa-sun"></i>' : '<i class="fas fa-moon"></i>';
}

// === Scroll Animations ===
function initScrollAnimations() {
    const currentPath = location.pathname;
    const lastPath = sessionStorage.getItem('lastPage');
    const samePage = lastPath === currentPath;
    sessionStorage.setItem('lastPage', currentPath);

    const els = document.querySelectorAll('[data-animate]');

    els.forEach(el => {
        // If same page (e.g. filtering categories) — instantly show non-product elements
        if (samePage && !el.closest('.products-grid, .categories-grid')) {
            el.classList.add('animated');
            el.style.transitionDuration = '0s';
            return;
        }
    });

    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting && !entry.target.classList.contains('animated')) {
                const delay = entry.target.dataset.delay || 0;
                setTimeout(() => {
                    entry.target.style.transitionDuration = '';
                    entry.target.classList.add('animated');
                }, parseInt(delay));
                observer.unobserve(entry.target);
            }
        });
    }, { threshold: 0.1, rootMargin: '0px 0px -40px 0px' });

    els.forEach(el => {
        if (!el.classList.contains('animated')) {
            observer.observe(el);
        }
    });
}

// === Header scroll effect ===
function initHeader() {
    const header = document.querySelector('.header');
    let lastScroll = 0;

    window.addEventListener('scroll', () => {
        const scrollY = window.scrollY;
        if (scrollY > 50) {
            header.classList.add('scrolled');
        } else {
            header.classList.remove('scrolled');
        }
        lastScroll = scrollY;
    });
}

// === Mobile Menu ===
function initBurger() {
    const burger = document.getElementById('burger');
    const nav = document.getElementById('mainNav');

    if (!burger || !nav) return;

    burger.addEventListener('click', () => {
        burger.classList.toggle('active');
        nav.classList.toggle('open');
        // Don't block scroll for dropdown menu
    });

    nav.querySelectorAll('a, .btn').forEach(link => {
        link.addEventListener('click', () => {
            burger.classList.remove('active');
            nav.classList.remove('open');
        });
    });

    // Close menu when clicking outside
    document.addEventListener('click', (e) => {
        if (nav.classList.contains('open') && !nav.contains(e.target) && !burger.contains(e.target)) {
            burger.classList.remove('active');
            nav.classList.remove('open');
        }
    });
}

// === Add to Cart ===
function initCart() {
    document.addEventListener('click', (e) => {
        const btn = e.target.closest('.btn--add-cart');
        if (!btn) return;

        // Skip if handled by product detail page (has services section)
        if (btn.dataset.useQty === 'true' && document.querySelector('.product-detail__services')) return;

        const productId = btn.dataset.productId;
        let quantity = 1;

        if (btn.dataset.useQty === 'true') {
            const qtyInput = document.getElementById('productQty');
            if (qtyInput) quantity = parseInt(qtyInput.value) || 1;
        } else if (btn.dataset.useCardQty === 'true') {
            const card = btn.closest('.product-card');
            const qtyInput = card ? card.querySelector('.card-qty') : null;
            if (qtyInput) quantity = parseInt(qtyInput.value) || 1;
        }

        // Button animation
        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i>';
        btn.disabled = true;

        fetch('/cart/add/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCSRFToken(),
            },
            body: JSON.stringify({ product_id: productId, quantity: quantity }),
        })
        .then(r => r.json())
        .then(data => {
            if (data.success) {
                // Update badge
                const badge = document.getElementById('cartBadge');
                if (badge) {
                    badge.textContent = data.cart_count;
                    badge.classList.remove('bump');
                    void badge.offsetWidth; // trigger reflow
                    badge.classList.add('bump');
                }

                showToast(data.message || 'Добавлено в корзину');

                // Clear saved quantity
                sessionStorage.removeItem('qty_' + productId);
                // Reset quantity input to 1
                if (btn.dataset.useCardQty === 'true') {
                    const card = btn.closest('.product-card');
                    const qtyInput = card ? card.querySelector('.card-qty') : null;
                    if (qtyInput) { qtyInput.value = 1; updateCardPrice(qtyInput); }
                } else if (btn.dataset.useQty === 'true') {
                    const qtyInput = document.getElementById('productQty');
                    if (qtyInput) { qtyInput.value = 1; updateCardPrice(qtyInput); }
                }

                // Restore button
                const isDetailBtn = btn.dataset.useQty === 'true';
                const isCircle = btn.classList.contains('btn--cart-circle');
                btn.innerHTML = isDetailBtn
                    ? '<i class="fas fa-check"></i> Добавлено!'
                    : '<i class="fas fa-check"></i>';
                setTimeout(() => {
                    btn.innerHTML = isDetailBtn
                        ? '<i class="fas fa-cart-plus"></i> Добавить в корзину'
                        : '<i class="fas fa-cart-plus"></i>';
                    btn.disabled = false;
                }, 1300);
            }
        })
        .catch(() => {
            const isDetailBtn = btn.dataset.useQty === 'true';
            btn.innerHTML = isDetailBtn
                ? '<i class="fas fa-cart-plus"></i> Добавить в корзину'
                : '<i class="fas fa-cart-plus"></i>';
            btn.disabled = false;
            showToast('Ошибка при добавлении');
        });
    });
}

// === Quantity Selector (product detail) ===
function initQuantity() {
    document.addEventListener('click', (e) => {
        const btn = e.target.closest('.quantity-btn');
        if (!btn) return;

        // Check if this is a cart page quantity button (has data-item)
        if (btn.dataset.item) return;

        const action = btn.dataset.action;
        const selector = btn.closest('.quantity-selector');
        const input = selector.querySelector('.quantity-input');
        let val = parseInt(input.value) || 1;

        if (action === 'plus') val = Math.min(val + 1, 99);
        if (action === 'minus') val = Math.max(val - 1, 1);

        input.value = val;
        updateCardPrice(input);
        saveProductQty(input);
    });

    // Manual input
    document.addEventListener('input', (e) => {
        if (!e.target.classList.contains('quantity-input')) return;
        if (e.target.closest('[data-item]')) return;
        let val = parseInt(e.target.value);
        if (val < 1 || isNaN(val)) val = 1;
        if (val > 99) { val = 99; e.target.value = 99; }
        updateCardPrice(e.target);
        saveProductQty(e.target);
    });

    // Restore saved quantities on page load
    document.querySelectorAll('.product-card .card-qty').forEach(input => {
        const card = input.closest('.product-card');
        if (!card) return;
        const addBtn = card.querySelector('.btn--add-cart');
        if (!addBtn) return;
        const pid = addBtn.dataset.productId;
        const saved = sessionStorage.getItem('qty_' + pid);
        if (saved && parseInt(saved) > 1) {
            input.value = saved;
            updateCardPrice(input);
        }
    });

    // Restore on product detail page
    const detailBtn = document.querySelector('.product-detail__actions .btn--add-cart');
    const detailInput = document.getElementById('productQty');
    if (detailBtn && detailInput) {
        const pid = detailBtn.dataset.productId;
        const saved = sessionStorage.getItem('qty_' + pid);
        if (saved && parseInt(saved) > 1) {
            detailInput.value = saved;
            updateCardPrice(detailInput);
        }
    }
}

function saveProductQty(input) {
    // Save to sessionStorage keyed by product ID
    const card = input.closest('.product-card');
    if (card) {
        const btn = card.querySelector('.btn--add-cart');
        if (btn) sessionStorage.setItem('qty_' + btn.dataset.productId, input.value);
        return;
    }
    // Product detail page
    const detailBtn = document.querySelector('.product-detail__actions .btn--add-cart');
    if (detailBtn && input.id === 'productQty') {
        sessionStorage.setItem('qty_' + detailBtn.dataset.productId, input.value);
    }
}

function updateCardPrice(input) {
    // Product card (catalog)
    const card = input.closest('.product-card');
    if (card && card.dataset.unitPrice) {
        return animatePrice(card.querySelector('.product-card__current-price'), card.dataset.unitPrice, input);
    }
    // Product detail page
    const detail = input.closest('.product-detail__info') || input.closest('.product-detail');
    if (detail) {
        const wrapper = document.querySelector('[data-unit-price]');
        if (wrapper) {
            return animatePrice(wrapper.querySelector('.product-detail__price'), wrapper.dataset.unitPrice, input);
        }
    }
}

function animatePrice(priceEl, unitPrice, input) {
    if (!priceEl) return;
    const val = parseInt(input.value) || 1;
    const total = Math.round(parseFloat(unitPrice) * val);
    priceEl.textContent = total.toLocaleString('ru-RU') + ' ₽';
    priceEl.classList.remove('price-bump');
    void priceEl.offsetWidth;
    priceEl.classList.add('price-bump');
    setTimeout(() => priceEl.classList.remove('price-bump'), 300);
}

// === Cart Page ===
function initCartPage() {
    // Update quantity
    document.addEventListener('click', (e) => {
        const btn = e.target.closest('.quantity-btn[data-item]');
        if (!btn) return;

        const itemId = btn.dataset.item;
        const action = btn.dataset.action;
        const selector = btn.closest('.quantity-selector');
        const input = selector.querySelector('.quantity-input');
        let val = parseInt(input.value) || 1;

        if (action === 'plus') val++;
        if (action === 'minus') val = Math.max(val - 1, 1);

        input.value = val;
        updateCartItem(itemId, val);
    });

    // Remove from cart
    document.addEventListener('click', (e) => {
        const btn = e.target.closest('.cart-item__remove');
        if (!btn) return;

        const itemId = btn.dataset.item;
        const cartItem = btn.closest('.cart-item');

        cartItem.style.transform = 'translateX(100px)';
        cartItem.style.opacity = '0';

        setTimeout(() => {
            fetch('/cart/remove/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': getCSRFToken(),
                },
                body: JSON.stringify({ item_id: itemId }),
            })
            .then(r => r.json())
            .then(data => {
                if (data.success) {
                    cartItem.remove();
                    updateCartSummary(data.cart_count, data.cart_total);

                    const badge = document.getElementById('cartBadge');
                    if (badge) badge.textContent = data.cart_count;

                    if (data.cart_count === 0) {
                        location.reload();
                    }
                }
            });
        }, 300);
    });
}

function updateCartItem(itemId, quantity) {
    fetch('/cart/update/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCSRFToken(),
        },
        body: JSON.stringify({ item_id: itemId, quantity: quantity }),
    })
    .then(r => r.json())
    .then(data => {
        if (data.success) {
            const itemTotal = document.querySelector(`[data-item-total="${itemId}"]`);
            if (itemTotal) itemTotal.textContent = Math.round(data.item_total) + ' ₽';

            // Live update service items
            if (data.service_items) {
                data.service_items.forEach(si => {
                    const el = document.querySelector(`[data-svc-item="${si.id}"]`);
                    if (el) {
                        const priceEl = el.querySelector('.cart-service-item__price');
                        if (priceEl) priceEl.textContent = Math.round(si.total).toLocaleString('ru-RU') + ' ₽';
                        const infoEl = el.querySelector('.cart-service-item__info');
                        if (infoEl && si.pricing_type === 'per_unit') {
                            const spans = infoEl.querySelectorAll('span');
                            if (spans.length > 0) spans[0].textContent = si.unit_price + ' ₽ × ' + si.quantity + ' шт. = ' + Math.round(si.total) + ' ₽';
                        }
                    }
                });
            }

            updateCartSummary(data.cart_count, data.cart_total, data.services_total);

            const badge = document.getElementById('cartBadge');
            if (badge) badge.textContent = data.cart_count;
        }
    });
}

function updateCartSummary(count, total, servicesTotalVal) {
    const summaryCount = document.getElementById('summaryCount');
    const summaryTotal = document.getElementById('summaryTotal');
    const summaryServices = document.getElementById('summaryServices');
    if (summaryCount) summaryCount.textContent = count + ' шт.';
    if (summaryTotal) summaryTotal.textContent = Math.round(total) + ' ₽';
    if (summaryServices && servicesTotalVal !== undefined) summaryServices.textContent = Math.round(servicesTotalVal) + ' ₽';
}

// === Toast Notifications ===
function showToast(message) {
    const toast = document.getElementById('toast');
    const toastMsg = document.getElementById('toastMessage');
    if (!toast || !toastMsg) return;

    toastMsg.textContent = message;
    toast.classList.add('show');

    setTimeout(() => {
        toast.classList.remove('show');
    }, 3000);
}

// Make globally available
window.showToast = showToast;

// === Alert Auto-dismiss ===
function initAlerts() {
    document.querySelectorAll('.alert__close').forEach(btn => {
        btn.addEventListener('click', () => {
            btn.parentElement.style.transform = 'translateX(100%)';
            btn.parentElement.style.opacity = '0';
            setTimeout(() => btn.parentElement.remove(), 300);
        });
    });

    document.querySelectorAll('.alert').forEach(alert => {
        setTimeout(() => {
            alert.style.transform = 'translateX(100%)';
            alert.style.opacity = '0';
            setTimeout(() => alert.remove(), 300);
        }, 5000);
    });
}

// === Floating Balloons Background ===
function initFloatingBalloons() {
    const container = document.getElementById('floatingBalloons');
    if (!container) return;

    const colors = [
        '#ff6b8a', '#7c5cfc', '#ffd93d', '#6bcb77', '#4d96ff',
        '#ff9a9e', '#a78bfa', '#f093fb', '#ff7eb3', '#48dbfb',
        '#ff6348', '#1dd1a1', '#feca57', '#54a0ff', '#c44dff',
    ];
    const count = 20;

    for (let i = 0; i < count; i++) {
        const balloon = document.createElement('div');
        balloon.className = 'balloon-float';
        const color = colors[Math.floor(Math.random() * colors.length)];
        const size = Math.random() * 25 + 25;
        const sway = (Math.random() - 0.5) * 80;
        const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
        const opacity = isDark ? (Math.random() * 0.12 + 0.1) : (Math.random() * 0.08 + 0.06);
        const duration = Math.random() * 12 + 16;

        balloon.style.left = Math.random() * 100 + '%';
        balloon.style.width = size + 'px';
        balloon.style.height = (size * 1.25) + 'px';
        balloon.style.backgroundColor = color;
        balloon.style.color = color;
        balloon.style.animationDuration = duration + 's';
        // Negative delay = start mid-animation, so balloons are already flying
        balloon.style.animationDelay = (-Math.random() * duration) + 's';
        balloon.style.setProperty('--balloon-sway', sway + 'px');
        balloon.style.setProperty('--balloon-opacity', opacity);
        container.appendChild(balloon);
    }
}

// === Seasonal Effects ===
function initSeasonalEffects() {
    const body = document.body;

    // New Year — snowflakes falling down
    if (body.classList.contains('season-newyear')) {
        const flakes = ['❄', '❅', '❆', '✧', '⬥'];
        for (let i = 0; i < 35; i++) {
            const el = document.createElement('div');
            el.className = 'snowflake';
            el.textContent = flakes[Math.floor(Math.random() * flakes.length)];
            el.style.left = Math.random() * 100 + '%';
            el.style.fontSize = (Math.random() * 1.4 + 0.6) + 'rem';
            el.style.animationDuration = (Math.random() * 8 + 6) + 's';
            el.style.animationDelay = (-Math.random() * 14) + 's';
            el.style.setProperty('--snow-sway', (Math.random() - 0.5) * 80 + 'px');
            document.body.appendChild(el);
        }
    }

}

// === Lightbox (product image zoom) ===
function initLightbox() {
    const lightbox = document.getElementById('lightbox');
    const lightboxImg = document.getElementById('lightboxImg');
    const lightboxClose = document.getElementById('lightboxClose');
    if (!lightbox) return;

    document.addEventListener('click', (e) => {
        const zoomBtn = e.target.closest('.product-card__zoom');
        if (!zoomBtn) return;
        e.preventDefault();
        e.stopPropagation();
        lightboxImg.src = zoomBtn.dataset.fullImg;
        lightbox.classList.add('active');
    });

    lightboxClose.addEventListener('click', () => {
        lightbox.classList.remove('active');
        lightboxImg.src = '';
    });

    lightbox.addEventListener('click', (e) => {
        if (e.target === lightbox) {
            lightbox.classList.remove('active');
            lightboxImg.src = '';
        }
    });

    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && lightbox.classList.contains('active')) {
            lightbox.classList.remove('active');
            lightboxImg.src = '';
        }
    });
}

// === CSRF Token ===
function getCSRFToken() {
    const cookie = document.cookie.split('; ').find(c => c.startsWith('csrftoken='));
    if (cookie) return cookie.split('=')[1];

    const meta = document.querySelector('meta[name="csrf-token"]');
    if (meta) return meta.getAttribute('content');

    const input = document.querySelector('[name=csrfmiddlewaretoken]');
    if (input) return input.value;

    return '';
}
