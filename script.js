const modal = document.getElementById('modal');
const joinBtn = document.getElementById('joinBtn');
const closeModal = document.getElementById('closeModal');
const registerTab = document.getElementById('registerTab');
const loginTab = document.getElementById('loginTab');
const registerPanel = document.getElementById('registerPanel');
const loginPanel = document.getElementById('loginPanel');
const authMessage = document.getElementById('authMessage');

function openModal() {
  modal.classList.add('open');
  modal.setAttribute('aria-hidden', 'false');
  document.getElementById('displayName').focus();
}

function closeAccountModal() {
  modal.classList.remove('open');
  modal.setAttribute('aria-hidden', 'true');
  registerPanel.reset();
  loginPanel.reset();
  document.getElementById('strengthBar').style.width = '0';
  document.getElementById('strengthLabel').textContent = 'قوة كلمة المرور';
  document.querySelectorAll('.toggle-password').forEach((button) => {
    button.textContent = 'عرض';
    button.setAttribute('aria-label', 'إظهار كلمة المرور');
    button.setAttribute('aria-pressed', 'false');
  });
  joinBtn.focus();
}

function selectAuthTab(tab) {
  const isRegister = tab === 'register';
  registerTab.setAttribute('aria-selected', String(isRegister));
  loginTab.setAttribute('aria-selected', String(!isRegister));
  registerPanel.hidden = !isRegister;
  loginPanel.hidden = isRegister;
  authMessage.textContent = '';
  authMessage.className = 'auth-notice';
  (isRegister ? document.getElementById('displayName') : document.getElementById('loginEmail')).focus();
}

joinBtn.addEventListener('click', openModal);
closeModal.addEventListener('click', closeAccountModal);
registerTab.addEventListener('click', () => selectAuthTab('register'));
loginTab.addEventListener('click', () => selectAuthTab('login'));

modal.addEventListener('click', (event) => {
  if (event.target === modal) closeAccountModal();
});

document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape' && modal.classList.contains('open')) closeAccountModal();
});

async function submitAccountRequest(endpoint, payload, successMessage) {
  authMessage.textContent = 'جارٍ التحقق…';
  authMessage.className = 'auth-notice';
  try {
	const response = await fetch(endpoint, {
	  method: 'POST',
	  credentials: 'same-origin',
	  headers: { 'Content-Type': 'application/json' },
	  body: JSON.stringify(payload)
	});
	const result = await response.json().catch(() => ({}));
	if (!response.ok) throw new Error(result.error || 'تعذّر إكمال الطلب.');
	authMessage.textContent = successMessage;
	authMessage.className = 'auth-notice success';
  } catch (error) {
	authMessage.textContent = error.message || 'تعذّر الاتصال بالخادم.';
	authMessage.className = 'auth-notice error';
  }
}

registerPanel.addEventListener('submit', async (event) => {
  event.preventDefault();
  const password = document.getElementById('registerPassword').value;
  const confirmPassword = document.getElementById('confirmPassword').value;
  if (password !== confirmPassword) {
	authMessage.textContent = 'كلمتا المرور غير متطابقتين.';
	authMessage.className = 'auth-notice error';
	document.getElementById('confirmPassword').focus();
	return;
  }
  await submitAccountRequest('/api/register', {
	displayName: document.getElementById('displayName').value,
	username: document.getElementById('username').value,
	email: document.getElementById('registerEmail').value,
	password
  }, 'تم إنشاء الحساب وتسجيل الدخول بنجاح.');
});

loginPanel.addEventListener('submit', async (event) => {
  event.preventDefault();
  await submitAccountRequest('/api/login', {
	email: document.getElementById('loginEmail').value,
	password: document.getElementById('loginPassword').value
  }, 'تم تسجيل الدخول بنجاح.');
});

document.querySelectorAll('.toggle-password').forEach((button) => {
  button.addEventListener('click', () => {
	const input = button.parentElement.querySelector('input');
	const reveal = input.type === 'password';
	input.type = reveal ? 'text' : 'password';
	button.textContent = reveal ? 'إخفاء' : 'عرض';
	button.setAttribute('aria-label', reveal ? 'إخفاء كلمة المرور' : 'إظهار كلمة المرور');
	button.setAttribute('aria-pressed', String(reveal));
  });
});

const registerPassword = document.getElementById('registerPassword');
const strengthBar = document.getElementById('strengthBar');
const strengthLabel = document.getElementById('strengthLabel');
registerPassword.addEventListener('input', () => {
  const password = registerPassword.value;
  const score = [
	password.length >= 8,
	/[a-z]/i.test(password) && /[0-9]/.test(password),
	/[^a-zA-Z0-9]/.test(password),
	password.length >= 12
  ].filter(Boolean).length;
  const labels = ['قوة كلمة المرور', 'ضعيفة', 'متوسطة', 'جيدة', 'قوية'];
  const colors = ['#282d38', '#ed8b8b', '#e9c46a', '#8bd5a9', '#a7efcb'];
  strengthBar.style.width = `${score * 25}%`;
  strengthBar.style.background = colors[score];
  strengthLabel.textContent = labels[score];
});

document.getElementById('exploreBtn').addEventListener('click', () => {
  document.getElementById('discover').scrollIntoView({ behavior: 'smooth' });
});

document.getElementById('playBtn').addEventListener('click', (event) => {
  event.currentTarget.textContent = event.currentTarget.textContent === '▶' ? 'Ⅱ' : '▶';
});

const searchInput = document.getElementById('searchInput');
const cards = [...document.querySelectorAll('.card')];

function filterCards() {
  const query = searchInput.value.trim().toLowerCase();
  cards.forEach((card) => {
	const matches = card.textContent.toLowerCase().includes(query);
	card.style.display = matches ? '' : 'none';
  });
}

searchInput.addEventListener('input', filterCards);
document.getElementById('searchBtn').addEventListener('click', () => {
  searchInput.focus();
  filterCards();
});
