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

async function refreshSession() {
    const token = checkAuthentication();

    if (token) {
        try {
            const res = await fetch('/api/v1/auth/protected', {
                headers: {
                    Authorization: 'Bearer ' + token
                }
            });

            if (res.status !== 401 ||
                getCookie('token') !== token) return;

            document.cookie = 'token=; Path=/; Max-Age=0';
            checkAuthentication();

        } catch {
            return;
        }
    }

    const section = document.getElementById('add-review');

    if (section) section.hidden = true;

    if (document.getElementById('place-name')) {
        location.replace('index.html');
    }
}

window.addEventListener('pageshow', refreshSession);
window.addEventListener('focus', refreshSession);

/* Task 3 - Place Details */

function getPlaceIdFromURL() {
    return new URLSearchParams(window.location.search).get('id');
}

async function fetchPlaceDetails(token, id) {
    const headers = token ? {
        Authorization: 'Bearer ' + token
    } : {};

    const response = await fetch(
        '/api/v1/places/' + encodeURIComponent(id),
        {
            method: 'GET',
            headers: headers
        }
    );

    if (!response.ok) {
        throw new Error('Place unavailable');
    }

    return response.json();
}

function displayPlaceDetails(place) {
    const byId = id => document.getElementById(id);
    const owner = place.owner || {};

    document.querySelector('#place-details h1').textContent =
        place.title;

    byId('host').textContent = 'Host: ' +
        ([owner.first_name, owner.last_name]
            .filter(Boolean).join(' ') || 'Unknown');

    byId('price').textContent = 'Price per night: $' +
        Number(place.price).toFixed(2);

    byId('location').textContent = 'Location: ' +
        place.latitude + ', ' + place.longitude;

    byId('description').textContent =
        place.description || 'No description available.';

    const amenities = byId('amenities');
    amenities.replaceChildren();

    const names = (place.amenities || []).map(a => a.name);

    for (const name of names.length ? names : ['None listed']) {
        const li = document.createElement('li');
        li.textContent = name;
        amenities.append(li);
    }

    const list = byId('review-list');
    list.replaceChildren();

    byId('reviews').hidden = false;

    if (!place.reviews?.length) {
        list.textContent = 'No reviews yet.';
    }

    for (const review of place.reviews || []) {
        const card = document.createElement('article');
        card.className = 'review-card';

        const author = document.createElement('h3');
        author.textContent = 'Guest';

        const text = document.createElement('p');
        text.textContent = review.text;

        const rating = document.createElement('p');
        rating.textContent = 'Rating: ' + review.rating + '/5';

        card.append(author, text, rating);
        list.append(card);

        fetch('/api/v1/users/' + encodeURIComponent(review.user_id))
            .then(r => r.ok ? r.json() : null)
            .then(user => {
                if (user) {
                    author.textContent =
                        user.first_name + ' ' + user.last_name;
                }
            })
            .catch(() => {});
    }
}

async function showReviewForm() {
    const section = document.getElementById('add-review');

    if (!section) return;

    section.hidden = true;

    const token = checkAuthentication();

    if (!token || !section.dataset.placeId) return;

    try {
        const response = await fetch('/api/v1/auth/protected', {
            headers: {
                Authorization: 'Bearer ' + token
            }
        });

        section.hidden = !response.ok ||
            getCookie('token') !== token;

    } catch {
        section.hidden = true;
    }
}

document.addEventListener('DOMContentLoaded', async () => {
    const details = document.getElementById('place-details');

    if (!details) return;

    const id = getPlaceIdFromURL();
    const token = checkAuthentication();

    try {
        if (!id) {
            throw new Error('Missing ID');
        }

        const place = await fetchPlaceDetails(token, id);

        if (place.id !== id) {
            throw new Error('Invalid ID');
        }

        displayPlaceDetails(place);

    } catch {
        details.querySelector('h1').textContent =
            id ? 'Place unavailable' : 'Missing place ID';

        details.querySelector('.place-info').hidden = true;
        return;
    }

    document.getElementById('add-review').dataset.placeId = id;

    await showReviewForm();
});

window.addEventListener('pageshow', event => {
    if (event.persisted) {
        showReviewForm();
    }
});

/* Task 4 - Add Review */

function reviewLoginRequired() {
    document.cookie = 'token=; Path=/; Max-Age=0';
    window.location.replace('index.html');
}

async function openReviewPage() {
    const title = document.getElementById('place-name');

    if (!title) return;

    const form = document.getElementById('review-form');
    form.hidden = true;

    const token = getCookie('token');
    const id = getPlaceIdFromURL();

    if (!token) return reviewLoginRequired();

    try {
        const auth = await fetch('/api/v1/auth/protected', {
            headers: {
                Authorization: 'Bearer ' + token
            }
        });

        if (auth.status === 401) {
            return reviewLoginRequired();
        }

        if (!auth.ok) throw new Error();

        if (!id) {
            title.textContent = 'Missing place ID.';
            return;
        }

        const place = await fetchPlaceDetails(token, id);

        if (place.id !== id) throw new Error();

        title.textContent = place.title;
        form.hidden = false;

    } catch {
        title.textContent = 'Could not open this review form.';
    }
}

async function submitReview(token, placeId, reviewText, rating) {
    return fetch('/api/v1/reviews/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            Authorization: 'Bearer ' + token
        },
        body: JSON.stringify({
            text: reviewText,
            place_id: placeId,
            rating: rating
        })
    });
}

document.addEventListener('DOMContentLoaded', () => {
    const form = document.getElementById('review-form');

    if (!form) return;

    const id = getPlaceIdFromURL();
    const button = form.querySelector('button[type="submit"]');
    const message = document.getElementById('error-message');

    form.addEventListener('submit', async event => {
        event.preventDefault();

        if (button.disabled) return;

        const token = getCookie('token');

        if (!token) return reviewLoginRequired();

        const text = form.elements.review.value.trim();
        const rating = Number(form.elements.rating.value);

        message.style.color = '';

        if (!id || !text || !Number.isInteger(rating) ||
            rating < 1 || rating > 5) {

            message.textContent =
                'Check the place, review and rating.';
            return;
        }

        button.disabled = true;
        message.textContent = '';

        try {
            const response = await submitReview(
                token, id, text, rating
            );

            if (response.status === 401) {
                return reviewLoginRequired();
            }

            if (!response.ok) {
                const data = await response.json()
                    .catch(() => ({}));

                message.textContent = data.error ||
                    data.message || 'Review not saved.';

                return;
            }

            form.reset();

            message.style.color = '#00796b';
            message.textContent =
                'Review submitted successfully!';

            if (document.getElementById('place-details')) {
                try {
                    const place = await fetchPlaceDetails(
                        token, id
                    );

                    displayPlaceDetails(place);

                } catch {
                    message.textContent +=
                        ' Reload to see your review.';
                }
            }

        } catch {
            message.textContent =
                'Could not confirm submission. Check your connection.';

        } finally {
            button.disabled = false;
        }
    });

    openReviewPage();
});

window.addEventListener('pageshow', event => {
    if (event.persisted) {
        openReviewPage();
    }
});

// Update the open page when the session cookie expires.

let lastToken = getCookie('token');

setInterval(() => {
    const current = getCookie('token');

    if (current === lastToken) return;

    lastToken = current;

    refreshSession();

    if (current) {
        showReviewForm();
        openReviewPage();
    }
}, 2000);
