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

/* HBnB Part 4 - Task 2: Index */

function getCookie(name) {
    const prefix = name + '=';
    const entry = document.cookie.split(';')
        .map(item => item.trim())
        .find(item => item.startsWith(prefix));

    if (!entry) return '';

    try {
        return decodeURIComponent(entry.slice(prefix.length));
    } catch {
        return '';
    }
}

function checkAuthentication() {
    const token = getCookie('token');
    const loginLink = document.getElementById('login-link');

    if (loginLink) {
        loginLink.hidden = Boolean(token);
    }

    return token;
}

async function fetchPlaces(token) {
    const headers = {};

    if (token) {
        headers.Authorization = 'Bearer ' + token;
    }

    const response = await fetch('/api/v1/places/', {
        method: 'GET',
        headers: headers
    });

    if (!response.ok) {
        throw new Error('Could not load places.');
    }

    const places = await response.json();

    if (!Array.isArray(places)) {
        throw new Error('Invalid response.');
    }

    return places;
}

function displayPlaces(places) {
    const list = document.getElementById('places-list');

    list.replaceChildren();

    for (const place of places) {
        const card = document.createElement('article');

        card.className = 'place-card';
        card.dataset.price = place.price;

        const title = document.createElement('h2');
        title.textContent = place.title || place.name;

        const description = document.createElement('p');
        description.textContent = place.description || '';

        const location = document.createElement('p');

        if (place.latitude != null && place.longitude != null) {
            location.textContent = 'Location: ' +
                place.latitude + ', ' + place.longitude;
        } else {
            location.textContent = place.location || '';
        }

        const price = document.createElement('p');
        price.textContent = 'Price per night: $' +
            Number(place.price).toFixed(2);

        const details = document.createElement('a');

        details.className = 'details-button';
        details.href = 'place.html?id=' +
            encodeURIComponent(place.id);
        details.textContent = 'View Details';

        card.append(title, description, location, price, details);
        list.appendChild(card);
    }

    filterPlaces();
}

function filterPlaces() {
    const value = document.getElementById('price-filter').value;
    const limit = value === 'all' ? Infinity : Number(value);

    const cards = document.querySelectorAll(
        '#places-list .place-card'
    );

    let count = 0;

    cards.forEach(card => {
        card.hidden = Number(card.dataset.price) > limit;

        if (!card.hidden) {
            count++;
        }
    });

    const status = document.getElementById('places-status');

    if (!cards.length) {
        status.textContent = 'No places available yet.';
    } else if (!count) {
        status.textContent = 'No places within this budget.';
    } else {
        status.textContent = count +
            (count === 1 ? ' place' : ' places');
    }
}

document.addEventListener('DOMContentLoaded', async () => {
    const token = checkAuthentication();

    const filter = document.getElementById('price-filter');

    if (!filter || !document.getElementById('places-list')) {
        return;
    }

    filter.addEventListener('change', filterPlaces);

    try {
        const places = await fetchPlaces(token);
        displayPlaces(places);
        filter.disabled = false;
    } catch {
        document.getElementById('places-status').textContent =
            'Could not load places. Check the server and reload.';
    }
});

window.addEventListener('pageshow', checkAuthentication);
