const API_BASE = "";


const CATEGORY_IMAGES = {
  food: "img/food.jpg",
  transport: "img/transport.jpg",
  cafe: "img/cafe.jpg",
  subs: "img/subs.jpg",
  health: "img/health.jpg",
  fun: "img/fun.jpg",
  edu: "img/edu.jpg",
  home: "img/home.jpg",
  sport: "img/sport.jpg",
  clothes: "img/clothes.jpg",
  gifts: "img/gifts.jpg"
};

function getToken() {
  return localStorage.getItem("token");
}

function setToken(token) {
  if (token) {
    localStorage.setItem("token", token);
  } else {
    localStorage.removeItem("token");
  }
}

async function apiRequest(url, options = {}) {
  const token = getToken();
  const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
  if (token) {
    headers["Authorization"] = "Bearer " + token;
  }
  const response = await fetch(API_BASE + url, { ...options, headers });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || "Ошибка запроса");
  }
  return data;
}

function renderAuthBar() {
  const container = document.getElementById("auth-bar");
  if (!container) return;

  const token = getToken();
  if (!token) {
    container.innerHTML = '<a href="login.html">Войти</a> / <a href="register.html">Регистрация</a>';
  } else {
    container.innerHTML = '<a href="#" id="logout-link">Выйти</a>';
    const logout = document.getElementById("logout-link");
    logout.addEventListener("click", function (e) {
      e.preventDefault();
      setToken(null);
      window.location.href = "/";
    });
  }
}

function initLoginForm() {
  const form = document.getElementById("login-form");
  if (!form) return;

  const usernameInput = document.getElementById("login-username");
  const passwordInput = document.getElementById("login-password");
  const resultBox = document.getElementById("login-result");

  form.addEventListener("submit", async function (event) {
    event.preventDefault();
    resultBox.textContent = "";

    if (!usernameInput.value.trim()) {
      resultBox.textContent = "Введите имя пользователя";
      return;
    }
    if (passwordInput.value.length < 6) {
      resultBox.textContent = "Пароль слишком короткий";
      return;
    }

    try {
      const data = await apiRequest("/api/login", {
        method: "POST",
        body: JSON.stringify({
          username: usernameInput.value.trim(),
          password: passwordInput.value,
        }),
      });
      setToken(data.token);
      window.location.href = "/catalog.html";
    } catch (err) {
      resultBox.textContent = err.message;
    }
  });
}

function initRegisterForm() {
  const form = document.getElementById("register-form");
  if (!form) return;

  const usernameInput = document.getElementById("reg-username");
  const emailInput = document.getElementById("reg-email");
  const passwordInput = document.getElementById("reg-password");
  const resultBox = document.getElementById("register-result");

  form.addEventListener("submit", async function (event) {
    event.preventDefault();
    resultBox.textContent = "";

    if (usernameInput.value.trim().length < 2) {
      resultBox.textContent = "Имя слишком короткое";
      return;
    }
    if (!emailInput.value.includes("@")) {
      resultBox.textContent = "Введите корректный email";
      return;
    }
    if (passwordInput.value.length < 6) {
      resultBox.textContent = "Пароль должен быть не менее 6 символов";
      return;
    }

    try {
      const data = await apiRequest("/api/register", {
        method: "POST",
        body: JSON.stringify({
          username: usernameInput.value.trim(),
          email: emailInput.value.trim(),
          password: passwordInput.value,
        }),
      });
      setToken(data.token);
      window.location.href = "/catalog.html";
    } catch (err) {
      resultBox.textContent = err.message;
    }
  });
}

let allExpensesCache = [];

async function loadCatalogFromServer() {
  const container = document.getElementById("catalog-cards");
  if (!container) return;

  if (!getToken()) {
    container.innerHTML = '<p>Чтобы увидеть свои траты, <a href="login.html">войдите</a> или <a href="register.html">зарегистрируйтесь</a>.</p>';
    return;
  }

  container.innerHTML = "<p>Загрузка трат…</p>";

  try {
    const expenses = await apiRequest("/api/expenses");
    allExpensesCache = expenses;
    renderCatalogCards(expenses);
  } catch (err) {
    container.innerHTML = '<p class="field-error">Ошибка загрузки: ' + err.message + "</p>";
  }
}

function renderCatalogCards(expenses) {
  const container = document.getElementById("catalog-cards");
  container.innerHTML = "";

  if (expenses.length === 0) {
    container.innerHTML = "<p>Записей пока нет.</p>";
    return;
  }

  expenses.forEach(function (item) {
    const imgSrc = CATEGORY_IMAGES[item.category_code] || "img/logo.svg";
    const card = document.createElement("article");
    card.className = "card";
    card.innerHTML =
      '<img src="' + imgSrc + '" alt="' + item.category_title + '">' +
      "<h3>" + item.title + "</h3>" +
      '<p class="meta">' + item.date + " · " + item.category_title + "</p>" +
      '<p class="sum">' + Number(item.amount).toLocaleString("ru-RU") + " ₽</p>" +
      '<p><a href="item.html?id=' + item.id + '">Подробнее</a></p>';
    container.appendChild(card);
  });
}

function initCatalogFilter() {
  const filterForm = document.getElementById("filter-form");
  if (!filterForm) return;

  const categorySelect = document.getElementById("filter-category");
  const sortSelect = document.getElementById("filter-sort");

  filterForm.addEventListener("submit", async function (event) {
    event.preventDefault();
    const params = new URLSearchParams();
    if (categorySelect.value) params.append("category", categorySelect.value);
    if (sortSelect.value) params.append("sort", sortSelect.value);

    try {
      const expenses = await apiRequest("/api/expenses?" + params.toString());
      renderCatalogCards(expenses);
    } catch (err) {
      alert(err.message);
    }
  });
}

async function initItemPage() {
  const itemContainer = document.getElementById("item-content");
  if (!itemContainer) return;

  if (!getToken()) {
    itemContainer.innerHTML = '<p>Требуется <a href="login.html">вход</a>.</p>';
    return;
  }

  const params = new URLSearchParams(window.location.search);
  const id = params.get("id") || "1";

  itemContainer.innerHTML = "<p>Загрузка…</p>";

  try {
    const item = await apiRequest("/api/expenses/" + encodeURIComponent(id));
    const imgSrc = CATEGORY_IMAGES[item.category_code] || "img/logo.svg";
    itemContainer.innerHTML =
      '<img src="' + imgSrc + '" alt="' + item.category_title + '" style="max-width:400px">' +
      "<h1>" + item.title + "</h1>" +
      '<p class="sum">' + Number(item.amount).toLocaleString("ru-RU") + " ₽</p>" +
      "<p>Дата: " + item.date + "</p>" +
      "<p>Категория: " + item.category_title + "</p>" +
      "<p>" + (item.comment || "") + "</p>" +
      '<p><a href="catalog.html">← Вернуться в каталог</a></p>';
  } catch (err) {
    itemContainer.innerHTML = '<p class="field-error">' + err.message + "</p>";
  }
}

function initAddExpenseForm() {
  const form = document.getElementById("expense-form");
  if (!form) return;

  const titleInput = document.getElementById("expense-title");
  const sumInput = document.getElementById("expense-sum");
  const categorySelect = document.getElementById("expense-category");
  const dateInput = document.getElementById("expense-date");
  const commentInput = document.getElementById("expense-comment");
  const resultBox = document.getElementById("expense-result");

  form.addEventListener("submit", async function (event) {
    event.preventDefault();
    resultBox.textContent = "";

    if (!getToken()) {
      resultBox.textContent = "Сначала войдите в аккаунт.";
      return;
    }
    if (titleInput.value.trim().length < 2) {
      resultBox.textContent = "Укажите название траты";
      return;
    }
    const sumValue = Number(sumInput.value);
    if (isNaN(sumValue) || sumValue <= 0) {
      resultBox.textContent = "Сумма должна быть больше нуля";
      return;
    }

    try {
      await apiRequest("/api/expenses", {
        method: "POST",
        body: JSON.stringify({
          title: titleInput.value.trim(),
          amount: sumValue,
          category_code: categorySelect.value,
          date: dateInput.value || new Date().toISOString().slice(0, 10),
          comment: commentInput.value.trim(),
        }),
      });
      resultBox.textContent = "Запись сохранена в базе данных!";
      form.reset();
    } catch (err) {
      resultBox.textContent = err.message;
    }
  });
}

function initCurrencyRates() {
  const ratesContainer = document.getElementById("currency-rates");
  if (!ratesContainer) return;

  ratesContainer.textContent = "Загрузка курсов валют…";

  fetch("https://www.cbr-xml-daily.ru/daily_json.js")
    .then(function (response) {
      if (!response.ok) throw new Error("Ошибка сервера: " + response.status);
      return response.json();
    })
    .then(function (data) {
      const usd = data.Valute.USD.Value;
      const eur = data.Valute.EUR.Value;
      ratesContainer.textContent =
        "Курсы ЦБ РФ: 1 USD = " + usd.toFixed(2) + " ₽, 1 EUR = " + eur.toFixed(2) + " ₽";
    })
    .catch(function () {
      ratesContainer.textContent = "Не удалось загрузить курсы валют (нет сети).";
    });
}

document.addEventListener("DOMContentLoaded", function () {
  renderAuthBar();
  initLoginForm();
  initRegisterForm();
  initCatalogFilter();
  loadCatalogFromServer();
  initItemPage();
  initAddExpenseForm();
  initCurrencyRates();
});