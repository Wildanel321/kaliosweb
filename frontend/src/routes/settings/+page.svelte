<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import AppShell from '$lib/components/AppShell.svelte';
	import StatePanel from '$lib/components/StatePanel.svelte';
	import { apiFetch } from '$lib/api';
	import { authState, type AuthUser, type UserRole } from '$lib/stores/auth.svelte';

	interface RuntimeSettings {
		monitoring_interval_seconds: number;
		max_terminal_sessions: number;
		max_upload_mb: number;
		docker_enabled: boolean;
		allowed_file_roots: string[];
		cpu_warning_percent: number;
		ram_warning_percent: number;
		disk_warning_percent: number;
	}

	let loading = $state(true);
	let error = $state('');
	let feedback = $state('');
	let runtime = $state<RuntimeSettings | null>(null);
	let rootsText = $state('');
	let users = $state<AuthUser[]>([]);

	let currentPassword = $state('');
	let newPassword = $state('');
	let passwordMsg = $state('');

	let newUsername = $state('');
	let newUserPassword = $state('');
	let newUserRole = $state<UserRole>('operator');

	async function loadAll() {
		loading = true;
		error = '';
		try {
			runtime = await apiFetch<RuntimeSettings>('/settings');
			rootsText = runtime.allowed_file_roots.join('\n');
			if (authState.user?.role === 'admin') {
				const uRes = await apiFetch<{ items: AuthUser[] }>('/settings/users');
				users = uRes.items;
			}
		} catch (err) {
			error = err instanceof Error ? err.message : 'Unable to load settings.';
		} finally {
			loading = false;
		}
	}

	onMount(async () => {
		const status = await authState.refresh();
		if (!status?.authenticated) {
			goto('/login');
			return;
		}
		await loadAll();
	});

	async function handlePasswordChange(event: SubmitEvent) {
		event.preventDefault();
		passwordMsg = '';
		try {
			await apiFetch('/auth/change-password', {
				method: 'POST',
				body: JSON.stringify({ current_password: currentPassword, new_password: newPassword })
			});
			currentPassword = '';
			newPassword = '';
			passwordMsg = 'Password updated successfully.';
		} catch (err) {
			passwordMsg = err instanceof Error ? err.message : 'Failed to update password.';
		}
	}

	async function handleSaveRuntime(event: SubmitEvent) {
		event.preventDefault();
		if (!runtime) return;
		feedback = '';
		try {
			const payload: RuntimeSettings = {
				...runtime,
				allowed_file_roots: rootsText
					.split('\n')
					.map((s) => s.trim())
					.filter(Boolean)
			};
			runtime = await apiFetch<RuntimeSettings>('/settings', {
				method: 'PUT',
				body: JSON.stringify(payload)
			});
			feedback = 'Runtime configuration saved.';
		} catch (err) {
			feedback = err instanceof Error ? err.message : 'Failed to save runtime configuration.';
		}
	}

	async function handleCreateUser(event: SubmitEvent) {
		event.preventDefault();
		feedback = '';
		try {
			await apiFetch('/settings/users', {
				method: 'POST',
				body: JSON.stringify({
					username: newUsername.trim(),
					password: newUserPassword,
					role: newUserRole
				})
			});
			newUsername = '';
			newUserPassword = '';
			feedback = 'User account created.';
			await loadAll();
		} catch (err) {
			feedback = err instanceof Error ? err.message : 'Unable to create user.';
		}
	}

	async function toggleUserActive(target: AuthUser) {
		feedback = '';
		try {
			await apiFetch(`/settings/users/${target.id}`, {
				method: 'PATCH',
				body: JSON.stringify({ is_active: !target.is_active })
			});
			await loadAll();
		} catch (err) {
			feedback = err instanceof Error ? err.message : 'Unable to update user status.';
		}
	}
</script>

<AppShell title="Settings" subtitle="Account security, resource limits, and role-based access management.">
	{#if loading}
		<StatePanel kind="loading" title="Loading configuration" message="Fetching security policies and account settings..." />
	{:else if error}
		<StatePanel kind="error" title="Settings unavailable" message={error} actionLabel="Retry" onAction={loadAll} />
	{:else}
		{#if feedback}
			<div role="status" class="rounded border border-[#22D3EE]/40 bg-[#121821] px-4 py-3 text-sm text-[#E6EDF3]">
				{feedback}
			</div>
		{/if}

		<div class="grid gap-6 lg:grid-cols-2">
			<!-- Password Management -->
			<section class="rounded-md border border-[#263244] bg-[#121821] p-5">
				<h2 class="text-base font-semibold text-[#E6EDF3] mb-4">Change Account Password</h2>
				<form onsubmit={handlePasswordChange} class="space-y-4">
					{#if passwordMsg}
						<p class="text-sm text-[#22D3EE]">{passwordMsg}</p>
					{/if}
					<div>
						<label for="cur-pw" class="block text-xs font-medium text-[#9FB0C3] mb-1">Current Password</label>
						<input
							id="cur-pw"
							type="password"
							bind:value={currentPassword}
							required
							class="w-full min-h-11 rounded border border-[#263244] bg-[#0B0F14] px-3 py-2 text-sm text-[#E6EDF3]"
						/>
					</div>
					<div>
						<label for="new-pw" class="block text-xs font-medium text-[#9FB0C3] mb-1">New Password (min 10 chars)</label>
						<input
							id="new-pw"
							type="password"
							bind:value={newPassword}
							minlength={10}
							required
							class="w-full min-h-11 rounded border border-[#263244] bg-[#0B0F14] px-3 py-2 text-sm text-[#E6EDF3]"
						/>
					</div>
					<button
						type="submit"
						class="min-h-11 rounded bg-[#22D3EE] px-4 py-2 text-sm font-semibold text-[#0B0F14] hover:bg-[#22D3EE]/90"
					>
						Update Password
					</button>
				</form>
			</section>

			<!-- Runtime & Resource Limits -->
			{#if runtime}
				<section class="rounded-md border border-[#263244] bg-[#121821] p-5">
					<h2 class="text-base font-semibold text-[#E6EDF3] mb-4">Hardware & Resource Limits</h2>
					<form onsubmit={handleSaveRuntime} class="space-y-4">
						<div class="grid gap-4 sm:grid-cols-2">
							<div>
								<label for="mon-int" class="block text-xs font-medium text-[#9FB0C3] mb-1">Monitoring Interval (3-5s)</label>
								<input
									id="mon-int"
									type="number"
									min={3}
									max={5}
									bind:value={runtime.monitoring_interval_seconds}
									disabled={authState.user?.role !== 'admin'}
									class="w-full min-h-11 rounded border border-[#263244] bg-[#0B0F14] px-3 py-2 text-sm text-[#E6EDF3]"
								/>
							</div>
							<div>
								<label for="max-term" class="block text-xs font-medium text-[#9FB0C3] mb-1">Max Active Terminals (1-4)</label>
								<input
									id="max-term"
									type="number"
									min={1}
									max={4}
									bind:value={runtime.max_terminal_sessions}
									disabled={authState.user?.role !== 'admin'}
									class="w-full min-h-11 rounded border border-[#263244] bg-[#0B0F14] px-3 py-2 text-sm text-[#E6EDF3]"
								/>
							</div>
						</div>
						<div>
							<label for="file-roots" class="block text-xs font-medium text-[#9FB0C3] mb-1">Allowed File Manager Roots (one path per line)</label>
							<textarea
								id="file-roots"
								rows={3}
								bind:value={rootsText}
								disabled={authState.user?.role !== 'admin'}
								class="w-full rounded border border-[#263244] bg-[#0B0F14] px-3 py-2 font-mono text-xs text-[#E6EDF3]"
							></textarea>
						</div>
						<label class="flex items-center gap-2 text-sm text-[#E6EDF3]">
							<input
								type="checkbox"
								bind:checked={runtime.docker_enabled}
								disabled={authState.user?.role !== 'admin'}
								class="h-4 w-4 accent-[#22D3EE]"
							/>
							<span>Enable Docker Labs integration</span>
						</label>
						{#if authState.user?.role === 'admin'}
							<button
								type="submit"
								class="min-h-11 rounded bg-[#22D3EE] px-4 py-2 text-sm font-semibold text-[#0B0F14] hover:bg-[#22D3EE]/90"
							>
								Save Policy
							</button>
						{:else}
							<p class="text-xs text-[#9FB0C3]">Only administrators can modify runtime policy.</p>
						{/if}
					</form>
				</section>
			{/if}
		</div>

		{#if authState.user?.role === 'admin'}
			<section class="rounded-md border border-[#263244] bg-[#121821] p-5 space-y-5">
				<h2 class="text-base font-semibold text-[#E6EDF3]">User Accounts & RBAC</h2>
				<form onsubmit={handleCreateUser} class="grid gap-3 sm:grid-cols-4">
					<div>
						<label for="add-user" class="block text-xs font-medium text-[#9FB0C3] mb-1">Username</label>
						<input
							id="add-user"
							type="text"
							bind:value={newUsername}
							required
							class="w-full min-h-11 rounded border border-[#263244] bg-[#0B0F14] px-3 py-2 text-sm text-[#E6EDF3]"
						/>
					</div>
					<div>
						<label for="add-pass" class="block text-xs font-medium text-[#9FB0C3] mb-1">Password</label>
						<input
							id="add-pass"
							type="password"
							bind:value={newUserPassword}
							minlength={10}
							required
							class="w-full min-h-11 rounded border border-[#263244] bg-[#0B0F14] px-3 py-2 text-sm text-[#E6EDF3]"
						/>
					</div>
					<div>
						<label for="add-role" class="block text-xs font-medium text-[#9FB0C3] mb-1">Role</label>
						<select
							id="add-role"
							bind:value={newUserRole}
							class="w-full min-h-11 rounded border border-[#263244] bg-[#0B0F14] px-3 py-2 text-sm text-[#E6EDF3]"
						>
							<option value="admin">admin</option>
							<option value="operator">operator</option>
							<option value="viewer">viewer</option>
						</select>
					</div>
					<div class="flex items-end">
						<button
							type="submit"
							class="w-full min-h-11 rounded bg-[#22D3EE] px-4 py-2 text-sm font-semibold text-[#0B0F14] hover:bg-[#22D3EE]/90"
						>
							Create User
						</button>
					</div>
				</form>

				<div class="overflow-x-auto">
					<table class="w-full text-left text-sm">
						<thead class="border-b border-[#263244] text-xs text-[#9FB0C3]">
							<tr>
								<th class="py-2 pr-4">Username</th>
								<th class="py-2 pr-4">Role</th>
								<th class="py-2 pr-4">State</th>
								<th class="py-2 pr-4">Last Login</th>
								<th class="py-2">Action</th>
							</tr>
						</thead>
						<tbody class="divide-y divide-[#263244]">
							{#each users as u}
								<tr>
									<td class="py-3 pr-4 font-medium text-[#E6EDF3]">{u.username}</td>
									<td class="py-3 pr-4 font-mono text-xs text-[#22D3EE]">{u.role}</td>
									<td class="py-3 pr-4 text-xs {u.is_active ? 'text-[#10B981]' : 'text-[#EF4444]'}">
										{u.is_active ? 'Active' : 'Disabled'}
									</td>
									<td class="py-3 pr-4 font-mono text-xs text-[#9FB0C3]">{u.last_login_at ?? 'Never'}</td>
									<td class="py-3">
										<button
											type="button"
											disabled={u.id === authState.user?.id}
											onclick={() => toggleUserActive(u)}
											class="min-h-11 rounded border border-[#263244] bg-[#192230] px-3 py-1 text-xs text-[#E6EDF3] hover:border-[#22D3EE] disabled:opacity-40"
										>
											{u.is_active ? 'Disable' : 'Enable'}
										</button>
									</td>
								</tr>
							{/each}
						</tbody>
					</table>
				</div>
			</section>
		{/if}
	{/if}
</AppShell>
