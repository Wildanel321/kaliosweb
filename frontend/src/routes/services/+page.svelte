<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import AppShell from '$lib/components/AppShell.svelte';
	import StatePanel from '$lib/components/StatePanel.svelte';
	import { apiFetch } from '$lib/api';
	import { authState } from '$lib/stores/auth.svelte';

	interface ServiceUnit {
		unit: string;
		load: string;
		active: string;
		sub: string;
		description: string;
		protected: boolean;
	}

	let loading = $state(true);
	let error = $state('');
	let feedback = $state('');
	let systemdAvailable = $state(true);
	let search = $state('');
	let units = $state<ServiceUnit[]>([]);
	let journalOutput = $state<{ unit: string; logs: string } | null>(null);

	async function loadServices() {
		loading = true;
		error = '';
		try {
			const params = new URLSearchParams();
			if (search.trim()) params.set('search', search.trim());
			const res = await apiFetch<{ systemd_available: boolean; items: ServiceUnit[] }>(`/services?${params}`);
			systemdAvailable = res.systemd_available;
			units = res.items;
		} catch (err) {
			error = err instanceof Error ? err.message : 'Unable to query systemd units.';
		} finally {
			loading = false;
		}
	}

	async function runAction(unit: string, op: 'start' | 'stop' | 'restart' | 'enable' | 'disable') {
		feedback = '';
		try {
			await apiFetch(`/services/${encodeURIComponent(unit)}/${op}`, { method: 'POST' });
			feedback = `Executed ${op} on ${unit}.`;
			await loadServices();
		} catch (err) {
			feedback = err instanceof Error ? err.message : `Failed to ${op} ${unit}.`;
		}
	}

	async function loadJournal(unit: string) {
		feedback = '';
		try {
			journalOutput = await apiFetch<{ unit: string; logs: string }>(
				`/services/${encodeURIComponent(unit)}/logs?lines=80`
			);
		} catch (err) {
			feedback = err instanceof Error ? err.message : `Unable to load journal for ${unit}.`;
		}
	}

	onMount(async () => {
		const status = await authState.refresh();
		if (!status?.authenticated) {
			goto('/login');
			return;
		}
		await loadServices();
	});
</script>

<svelte:window
	onkeydown={(e) => {
		if (e.key === 'Escape') journalOutput = null;
	}}
/>

<AppShell title="Service Manager" subtitle="Manage systemd units and inspect journald logs via privileged helper.">
	<form
		onsubmit={(e) => {
			e.preventDefault();
			loadServices();
		}}
		class="flex flex-wrap gap-3 rounded-md border border-[#263244] bg-[#121821] p-4"
	>
		<div class="flex-1 min-w-[220px]">
			<label for="svc-search" class="block text-xs font-medium text-[#9FB0C3] mb-1">Filter Service Units</label>
			<input
				id="svc-search"
				type="text"
				bind:value={search}
				placeholder="ssh.service, caddy, docker..."
				class="w-full min-h-11 rounded border border-[#263244] bg-[#0B0F14] px-3 py-2 text-sm text-[#E6EDF3]"
			/>
		</div>
		<div class="flex items-end">
			<button
				type="submit"
				class="min-h-11 rounded bg-[#22D3EE] px-4 py-2 text-sm font-semibold text-[#0B0F14]"
			>
				Search Units
			</button>
		</div>
	</form>

	{#if feedback}
		<div role="status" class="rounded border border-[#22D3EE]/40 bg-[#121821] px-4 py-3 text-sm text-[#E6EDF3]">
			{feedback}
		</div>
	{/if}

	{#if journalOutput}
		<section class="rounded-md border border-[#263244] bg-[#121821] p-4 space-y-2">
			<div class="flex items-center justify-between">
				<h2 class="font-mono text-xs font-semibold text-[#22D3EE]">journalctl: {journalOutput.unit}</h2>
				<button
					type="button"
					onclick={() => (journalOutput = null)}
					class="min-h-11 rounded border border-[#263244] px-3 py-1 text-xs text-[#E6EDF3]"
				>
					Close
				</button>
			</div>
			<pre class="max-h-72 overflow-auto rounded bg-[#0B0F14] p-3 font-mono text-xs text-[#E6EDF3] whitespace-pre-wrap">{journalOutput.logs || 'No log lines returned.'}</pre>
		</section>
	{/if}

	{#if loading}
		<StatePanel kind="loading" title="Scanning systemd units" message="Querying systemctl service state..." />
	{:else if error}
		<StatePanel kind="error" title="Service list unavailable" message={error} actionLabel="Retry" onAction={loadServices} />
	{:else if !systemdAvailable}
		<StatePanel
			kind="empty"
			title="systemd is not active on this host"
			message="This environment is not booted with PID 1 systemd (e.g., container or non-systemd host). Deploy on Kali Linux with systemd to manage services."
		/>
	{:else if units.length === 0}
		<StatePanel kind="empty" title="No units found" message="No systemd services match your search filter." />
	{:else}
		<div class="rounded-md border border-[#263244] bg-[#121821] overflow-x-auto">
			<table class="w-full text-left text-sm">
				<thead class="border-b border-[#263244] bg-[#0B0F14]/60 text-xs text-[#9FB0C3]">
					<tr>
						<th class="px-4 py-3 font-medium">Unit</th>
						<th class="px-4 py-3 font-medium">State</th>
						<th class="px-4 py-3 font-medium">Description</th>
						<th class="px-4 py-3 font-medium">Actions</th>
					</tr>
				</thead>
				<tbody class="divide-y divide-[#263244]">
					{#each units as unit}
						<tr class="hover:bg-[#192230]/50">
							<td class="px-4 py-2.5 font-mono text-xs text-[#E6EDF3]">{unit.unit}</td>
							<td class="px-4 py-2.5">
								<span
									class="rounded px-2 py-0.5 font-mono text-xs {unit.active === 'active'
										? 'bg-[#10B981]/15 text-[#10B981]'
										: 'bg-[#192230] text-[#9FB0C3]'}"
								>
									{unit.active} ({unit.sub})
								</span>
							</td>
							<td class="px-4 py-2.5 text-xs text-[#9FB0C3]">{unit.description}</td>
							<td class="px-4 py-2.5">
								<div class="flex flex-wrap items-center gap-2">
									<button
										type="button"
										onclick={() => loadJournal(unit.unit)}
										class="min-h-11 rounded border border-[#263244] bg-[#0B0F14] px-2.5 py-1 text-xs text-[#E6EDF3]"
									>
										Logs
									</button>
									{#if authState.user?.role === 'admin' && !unit.protected}
										{#if unit.active === 'active'}
											<button
												type="button"
												onclick={() => runAction(unit.unit, 'restart')}
												class="min-h-11 rounded border border-[#263244] bg-[#0B0F14] px-2.5 py-1 text-xs text-[#22D3EE]"
											>
												Restart
											</button>
											<button
												type="button"
												onclick={() => runAction(unit.unit, 'stop')}
												class="min-h-11 rounded border border-[#EF4444]/40 bg-[#0B0F14] px-2.5 py-1 text-xs text-[#FCA5A5]"
											>
												Stop
											</button>
										{:else}
											<button
												type="button"
												onclick={() => runAction(unit.unit, 'start')}
												class="min-h-11 rounded border border-[#10B981]/40 bg-[#0B0F14] px-2.5 py-1 text-xs text-[#10B981]"
											>
												Start
											</button>
										{/if}
									{/if}
								</div>
							</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
	{/if}
</AppShell>
