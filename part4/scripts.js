/* HBnB Part 4 - Login */
async function loginUser(email, password) {
    const response = await fetch('/api/v1/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password })
    });

    if (response.status === 401) {
        throw new Error('Invalid email or password.');
    }
    if (!response.ok) {
        throw new Error('Login failed. Please try again.');
    }

    const data = await response.json();
    if (!data || typeof data.access_token !== 'string' || !data.access_token.trim()) {
        throw new Error('The API did not return an access token.');
    }

    // Match Part 3's 15-minute JWT lifetime.
    const cookie = 'token=' + encodeURIComponent(data.access_token);
    const secure = location.protocol === 'https:' ? '; Secure' : '';
    document.cookie = cookie + '; Path=/; Max-Age=900; SameSite=Lax' + secure;
    if (!document.cookie.split('; ').includes(cookie)) {
        throw new Error('Enable cookies to log in.');
    }
    window.location.href = 'index.html';
}

document.addEventListener('DOMContentLoaded', () => {
    const form = document.getElementById('login-form');
    if (!form) return;

    const message = document.getElementById('error-message');
    const button = form.querySelector('button[type="submit"]');
    form.addEventListener('submit', async (event) => {
        event.preventDefault();
        if (button.disabled) return;
        message.textContent = '';
        button.disabled = true;
        try {
            const email = document.getElementById('email').value.trim();
            const password = document.getElementById('password').value;
            await loginUser(email, password);
        } catch (error) {
            message.textContent = error instanceof TypeError || error instanceof SyntaxError
                ? 'Cannot reach the HBnB API. Check the server.'
                : error.message;
        } finally {
            button.disabled = false;
        }
    });
});
