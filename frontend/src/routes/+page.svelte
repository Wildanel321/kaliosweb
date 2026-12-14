<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import AppShell from '$lib/components/AppShell.svelte';
	import StatePanel from '$lib/components/StatePanel.svelte';
	import { authState } from '$lib/stores/auth.svelte';

	onMount(async () => {
		const status = await authState.refresh();
		if (!status?.authenticated) {
			goto('/login');
		}
	});
</script>

{#if authState.loading}
	<main class="min-h-screen bg-[#0B0F14] p-6">
		<StatePanel kind="loading" title="Checking session" message="Verifying operator credentials..." />
	</main>
{:else if authState.authenticated}
	<AppShell title="System Overview" subtitle="Authenticated operator session active.">
		<div class="grid gap-4 sm:grid-cols-2">
			<a
				href="/audit"
				class="block rounded-md border border-[#263244] bg-[#121821] p-5 hover:border-[#22D3EE] transition-colors"
			>
				<div class="font-mono text-xs text-[#22D3EE]">LOG</div>
				<h2 class="mt-1 text-base font-semibold text-[#E6EDF3]">Activity Logs</h2>
				<p class="mt-1 text-sm text-[#9FB0C3]">Inspect authenticated actions and security events.</p>
			</a>
			<a
				href="/settings"
				class="block rounded-md border border-[#263244] bg-[#121821] p-5 hover:border-[#22D3EE] transition-colors"
			>
				<div class="font-mono text-xs text-[#22D3EE]">CFG</div>
				<h2 class="mt-1 text-base font-semibold text-[#E6EDF3]">Settings & RBAC</h2>
				<p class="mt-1 text-sm text-[#9FB0C3]">Configure resource limits, passwords, and operators.</p>
			</a>
		</div>
	</AppShell>
{/if}
