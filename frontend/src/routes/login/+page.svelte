<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { apiFetch } from '$lib/api';
	import { authState } from '$lib/stores/auth.svelte';

	let username = $state('');
	let password = $state('');
	let confirmPassword = $state('');
	let submitting = $state(false);
	let errorMessage = $state('');

	onMount(async () => {
		const status = await authState.refresh();
		if (status?.authenticated) {
			goto('/');
		}
	});

	async function handleSubmit(event: SubmitEvent) {
		event.preventDefault();
		errorMessage = '';

		if (!authState.initialized && password !== confirmPassword) {
			errorMessage = 'Passwords do not match.';
			return;
		}

		submitting = true;
		try {
			if (!authState.initialized) {
				await apiFetch('/auth/setup', {
					method: 'POST',
					body: JSON.stringify({ username: username.trim(), password })
				});
			} else {
				await apiFetch('/auth/login', {
					method: 'POST',
					body: JSON.stringify({ username: username.trim(), password })
				});
			}
			await authState.refresh();
			goto('/');
		} catch (err) {
			errorMessage = err instanceof Error ? err.message : 'Authentication failed.';
		} finally {
			submitting = false;
		}
	}
</script>

<main class="min-h-screen bg-[#0B0F14] text-[#E6EDF3] flex items-center justify-center p-4 sm:p-6">
	<section class="w-full max-w-md rounded-md border border-[#263244] bg-[#121821] p-6 sm:p-8">
		<div class="flex items-center gap-3 mb-6">
			<span class="inline-flex h-10 w-10 items-center justify-center rounded border border-[#22D3EE]/60 bg-[#0B0F14] font-mono text-sm font-semibold text-[#22D3EE]">
				KW
			</span>
			<div>
				<h1 class="text-lg font-semibold text-[#E6EDF3]">
					{authState.initialized ? 'Sign in to KaliWebOS' : 'Initialize KaliWebOS Administrator'}
				</h1>
				<p class="text-xs text-[#9FB0C3]">
					{authState.initialized
						? 'Authenticate to access the host control plane.'
						: 'Create the first administrator account for this Kali Linux node.'}
				</p>
			</div>
		</div>

		{#if authState.loading}
			<p class="text-sm text-[#9FB0C3]">Checking initialization state...</p>
		{:else if authState.error}
			<div role="alert" class="rounded border border-[#EF4444]/50 bg-[#EF4444]/10 p-3 text-sm text-[#FCA5A5]">
				{authState.error}
			</div>
		{:else}
			<form onsubmit={handleSubmit} class="space-y-4">
				{#if errorMessage}
					<div role="alert" class="rounded border border-[#EF4444]/50 bg-[#EF4444]/10 p-3 text-sm text-[#FCA5A5]">
						{errorMessage}
					</div>
				{/if}

				<div>
					<label for="auth-username" class="block text-sm font-medium text-[#E6EDF3] mb-1.5">
						Username
					</label>
					<input
						id="auth-username"
						type="text"
						bind:value={username}
						required
						autocomplete="username"
						placeholder="kaliadmin"
						class="w-full min-h-11 rounded border border-[#263244] bg-[#0B0F14] px-3 py-2 text-sm text-[#E6EDF3] placeholder:text-[#9FB0C3]/60"
					/>
				</div>

				<div>
					<label for="auth-password" class="block text-sm font-medium text-[#E6EDF3] mb-1.5">
						Password
					</label>
					<input
						id="auth-password"
						type="password"
						bind:value={password}
						required
						minlength={10}
						autocomplete={authState.initialized ? 'current-password' : 'new-password'}
						placeholder="Minimum 10 characters"
						class="w-full min-h-11 rounded border border-[#263244] bg-[#0B0F14] px-3 py-2 text-sm text-[#E6EDF3] placeholder:text-[#9FB0C3]/60"
					/>
					{#if !authState.initialized}
						<p class="mt-1 text-xs text-[#9FB0C3]">
							Include uppercase, lowercase, and at least one number.
						</p>
					{/if}
				</div>

				{#if !authState.initialized}
					<div>
						<label for="auth-confirm" class="block text-sm font-medium text-[#E6EDF3] mb-1.5">
							Confirm Password
						</label>
						<input
							id="auth-confirm"
							type="password"
							bind:value={confirmPassword}
							required
							minlength={10}
							autocomplete="new-password"
							class="w-full min-h-11 rounded border border-[#263244] bg-[#0B0F14] px-3 py-2 text-sm text-[#E6EDF3]"
						/>
					</div>
				{/if}

				<button
					type="submit"
					disabled={submitting}
					class="w-full min-h-11 rounded bg-[#22D3EE] px-4 py-2 text-sm font-semibold text-[#0B0F14] hover:bg-[#22D3EE]/90 disabled:opacity-50"
				>
					{#if submitting}
						Submitting...
					{:else if !authState.initialized}
						Create Administrator Account
					{:else}
						Sign In
					{/if}
				</button>
			</form>
		{/if}
	</section>
</main>
