export class ApiError extends Error {
	status: number;
	constructor(status: number, message: string) {
		super(message);
		this.status = status;
		this.name = 'ApiError';
	}
}

function readCookie(name: string): string {
	if (typeof document === 'undefined') return '';
	const prefix = `${encodeURIComponent(name)}=`;
	for (const part of document.cookie.split(';')) {
		const trimmed = part.trim();
		if (trimmed.startsWith(prefix)) {
			return decodeURIComponent(trimmed.slice(prefix.length));
		}
	}
	return '';
}

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
	const method = (init.method ?? 'GET').toUpperCase();
	const headers = new Headers(init.headers ?? {});

	if (!(init.body instanceof FormData) && init.body && !headers.has('Content-Type')) {
		headers.set('Content-Type', 'application/json');
	}

	if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) {
		const csrf = readCookie('kaliwebos_csrf');
		if (csrf) {
			headers.set('X-CSRF-Token', csrf);
		}
	}

	const response = await fetch(`/api/v1${path}`, {
		...init,
		headers,
		credentials: 'same-origin'
	});

	if (!response.ok) {
		let detail = `Request failed (${response.status})`;
		try {
			const body = await response.json();
			if (typeof body?.detail === 'string') {
				detail = body.detail;
			} else if (Array.isArray(body?.detail) && body.detail[0]?.msg) {
				detail = body.detail[0].msg;
			}
		} catch {
			// Ignore non-JSON error payloads
		}
		throw new ApiError(response.status, detail);
	}

	if (response.status === 204) {
		return undefined as T;
	}
	return (await response.json()) as T;
}

export function buildWsUrl(path: string): string {
	const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
	return `${proto}//${window.location.host}/api/v1${path}`;
}
