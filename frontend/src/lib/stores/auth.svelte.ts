import { apiFetch } from '$lib/api';

export type UserRole = 'admin' | 'operator' | 'viewer';

export interface AuthUser {
	id: number;
	username: string;
	role: UserRole;
	is_active: boolean;
	created_at: string;
	last_login_at: string | NoneOrString;
}

type NoneOrString = string | null;

interface AuthStatusResponse {
	initialized: boolean;
	authenticated: boolean;
	user: AuthUser | null;
}

class AuthState {
	loading = $state(true);
	initialized = $state(true);
	authenticated = $state(false);
	user = $state<AuthUser | null>(null);
	error = $state('');

	async refresh(): Promise<AuthStatusResponse | null> {
		this.loading = true;
		this.error = '';
		try {
			const res = await apiFetch<AuthStatusResponse>('/auth/status');
			this.initialized = res.initialized;
			this.authenticated = res.authenticated;
			this.user = res.user;
			return res;
		} catch (err) {
			this.error = err instanceof Error ? err.message : 'Unable to reach KaliWebOS backend.';
			return null;
		} finally {
			this.loading = false;
		}
	}

	async logout(): Promise<void> {
		try {
			await apiFetch('/auth/logout', { method: 'POST' });
		} finally {
			this.authenticated = false;
			this.user = null;
		}
	}
}

export const authState = new AuthState();
