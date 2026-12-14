<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import AppShell from '$lib/components/AppShell.svelte';
	import StatePanel from '$lib/components/StatePanel.svelte';
	import { apiFetch } from '$lib/api';
	import { authState } from '$lib/stores/auth.svelte';

	interface InstalledPkg {
		package: string;
		version: string;
		summary: string;
	}

	interface SearchPkg {
		package: string;
		summary: string;
	}

	interface UpgradablePkg {
		package: string;
		details: string;
	}

	let loading = $state(true);
	let error = $state('');
	let aptAvailable = $state(true);
	let activeTab = $state<'installed' | 'search' | 'upgradable'>('installed');
	let searchQuery = $state('');
	let installed = $state<InstalledPkg[]>([]);
	let searchResults = $state<SearchPkg[]>([]);
	let upgradable = $state<UpgradablePkg[]>([]);
	let totalInstalled = $state(0);
	let busy = $state(false);
	let outputLog = $state('');

	async function loadInstalled() {
		loading = true;
		error = '';
		try {
			const params = new URLSearchParams({ limit: '150' });
			if (searchQuery.trim()) params.set('search', searchQuery.trim());
			const res = await apiFetch<{ apt_available: boolean; total: number; items: InstalledPkg[] }>(
				`/packages/installed?${params}`
			);
			aptAvailable = res.apt_available;
			totalInstalled = res.total;
			installed = res.items;
		} catch (err) {
			error = err instanceof Error ? err.message : 'Unable to query installed packages.';
		} finally {
			loading = false;
		}
	}

	async function runSearch() {
		if (!searchQuery.trim()) return;
		loading = true;
		error = '';
		try {
			const res = await apiFetch<{ apt_available: boolean; items: SearchPkg[] }>(
				`/packages/search?q=${encodeURIComponent(searchQuery.trim())}`
			);
			aptAvailable = res.apt_available;
			searchResults = res.items;
		} catch (err) {
			error = err instanceof Error ? err.message : 'APT search failed.';
		} finally {
			loading = false;
		}
	}

	async function loadUpgradable() {
		loading = true;
		error = '';
		try {
			const res = await apiFetch<{ apt_available: boolean; items: UpgradablePkg[] }>('/packages/upgradable');
			aptAvailable = res.apt_available;
			upgradable = res.items;
		} catch (err) {
			error = err instanceof Error ? err.message : 'Unable to list upgradable packages.';
		} finally {
			loading = false;
		}
	}

	async function switchTab(tab: 'installed' | 'search' | 'upgradable') {
		activeTab = tab;
		if (tab === 'installed') await loadInstalled();
		else if (tab === 'upgradable') await loadUpgradable();
	}

	async function handleAptAction(action: 'update' | 'upgrade' | 'install' | 'remove', packages?: string[]) {
		busy = true;
		outputLog = '';
		try {
			const res = await apiFetch<{ output: { stdout: string; stderr: string } }>(`/packages/${action}`, {
				method: 'POST',
				body: packages ? JSON.stringify({ packages }) : undefined
			});
			outputLog = res.output?.stdout || `Completed apt ${action}.`;
			if (activeTab === 'installed') await loadInstalled();
			if (activeTab === 'upgradable') await loadUpgradable();
		} catch (err) {
			outputLog = err instanceof Error ? err.message : `APT ${action} failed.`;
		} finally {
			busy = false;
		}
	}

	onMount(async () => {
		const status = await authState.refresh();
		if (!status?.authenticated) {
			goto('/login');
			return;
		}
		await loadInstalled();
	});
</script>

<AppShell title="Package Manager" subtitle="Manage Debian and Kali APT packages via privileged helper.">
	<div class="flex flex-wrap items-center justify-between gap-3 rounded-md border border-[#263244] bg-[#121821] p-4">
		<div class="flex flex-wrap gap-2" role="tablist" aria-label="Package views">
			<button
				type="button"
				role="tab"
				aria-selected={activeTab === 'installed'}
				onclick={() => switchTab('installed')}
				class="min-h-11 rounded border px-3 py-1.5 text-xs font-medium {activeTab === 'installed'
					? 'border-[#22D3EE] bg-[#192230] text-[#E6EDF3]'
					: 'border-[#263244] bg-[#0B0F14] text-[#9FB0C3]'}"
			>
				Installed ({totalInstalled})
			</button>
			<button
				type="button"
				role="tab"
				aria-selected={activeTab === 'search'}
				onclick={() => switchTab('search')}
				class="min-h-11 rounded border px-3 py-1.5 text-xs font-medium {activeTab === 'search'
					? 'border-[#22D3EE] bg-[#192230] text-[#E6EDF3]'
					: 'border-[#263244] bg-[#0B0F14] text-[#9FB0C3]'}"
			>
				Search APT
			</button>
			<button
				type="button"
				role="tab"
				aria-selected={activeTab === 'upgradable'}
				onclick={() => switchTab('upgradable')}
				class="min-h-11 rounded border px-3 py-1.5 text-xs font-medium {activeTab === 'upgradable'
					? 'border-[#22D3EE] bg-[#192230] text-[#E6EDF3]'
					: 'border-[#263244] bg-[#0B0F14] text-[#9FB0C3]'}"
			>
				Upgradable
			</button>
		</div>

		{#if authState.user?.role === 'admin'}
			<div class="flex flex-wrap gap-2">
				<button
					type="button"
					disabled={busy}
					onclick={() => handleAptAction('update')}
					class="min-h-11 rounded border border-[#263244] bg-[#192230] px-3 py-1.5 text-xs font-medium text-[#E6EDF3] hover:border-[#22D3EE] disabled:opacity-40"
				>
					{busy ? 'Working...' : 'Run apt-get update'}
				</button>
				<button
					type="button"
					disabled={busy}
					onclick={() => handleAptAction('upgrade')}
					class="min-h-11 rounded bg-[#22D3EE] px-4 py-1.5 text-xs font-semibold text-[#0B0F14] disabled:opacity-40"
				>
					Upgrade All
				</button>
			</div>
		{/if}
	</div>

	{#if activeTab !== 'upgradable'}
		<form
			onsubmit={(e) => {
				e.preventDefault();
				if (activeTab === 'installed') loadInstalled();
				else runSearch();
			}}
			class="flex flex-wrap gap-3 rounded-md border border-[#263244] bg-[#121821] p-4"
		>
			<div class="flex-1 min-w-[220px]">
				<label for="pkg-query" class="block text-xs font-medium text-[#9FB0C3] mb-1">
					{activeTab === 'installed' ? 'Filter installed packages' : 'Search APT repository'}
				</label>
				<input
					id="pkg-query"
					type="text"
					bind:value={searchQuery}
					placeholder="curl, tmux, python3-pip..."
					class="w-full min-h-11 rounded border border-[#263244] bg-[#0B0F14] px-3 py-2 text-sm text-[#E6EDF3]"
				/>
			</div>
			<div class="flex items-end">
				<button
					type="submit"
					class="min-h-11 rounded bg-[#22D3EE] px-4 py-2 text-sm font-semibold text-[#0B0F14]"
				>
					{activeTab === 'installed' ? 'Filter' : 'Search Repository'}
				</button>
			</div>
		</form>
	{/if}

	{#if outputLog}
		<section class="rounded-md border border-[#263244] bg-[#121821] p-4 space-y-2">
			<div class="flex items-center justify-between">
				<h2 class="text-xs font-mono font-semibold text-[#22D3EE]">APT Operation Output</h2>
				<button type="button" onclick={() => (outputLog = '')} class="min-h-11 text-xs text-[#9FB0C3]">Clear</button>
			</div>
			<pre class="max-h-56 overflow-auto rounded bg-[#0B0F14] p-3 font-mono text-xs text-[#E6EDF3] whitespace-pre-wrap">{outputLog}</pre>
		</section>
	{/if}

	{#if loading}
		<StatePanel kind="loading" title="Querying APT database" message="Reading Debian package metadata..." />
	{:else if error}
		<StatePanel kind="error" title="Package query failed" message={error} actionLabel="Retry" onAction={loadInstalled} />
	{:else if !aptAvailable}
		<StatePanel
			kind="empty"
			title="APT / dpkg not detected on this host"
			message="This host does not expose dpkg-query or apt-cache. Deploy on Kali Linux to manage system packages."
		/>
	{:else if activeTab === 'installed'}
		{#if installed.length === 0}
			<StatePanel kind="empty" title="No packages matched" message="No installed packages matched your filter." />
		{:else}
			<div class="rounded-md border border-[#263244] bg-[#121821] overflow-x-auto">
				<table class="w-full text-left text-sm">
					<thead class="border-b border-[#263244] bg-[#0B0F14]/60 text-xs text-[#9FB0C3]">
						<tr>
							<th class="px-4 py-3 font-medium">Package</th>
							<th class="px-4 py-3 font-medium">Version</th>
							<th class="px-4 py-3 font-medium">Summary</th>
							<th class="px-4 py-3 font-medium">Action</th>
						</tr>
					</thead>
					<tbody class="divide-y divide-[#263244]">
						{#each installed as pkg}
							<tr class="hover:bg-[#192230]/50">
								<td class="px-4 py-2.5 font-mono text-xs text-[#E6EDF3]">{pkg.package}</td>
								<td class="px-4 py-2.5 font-mono text-xs text-[#22D3EE]">{pkg.version}</td>
								<td class="px-4 py-2.5 text-xs text-[#9FB0C3]">{pkg.summary}</td>
								<td class="px-4 py-2.5">
									{#if authState.user?.role === 'admin'}
										<button
											type="button"
											disabled={busy}
											onclick={() => handleAptAction('remove', [pkg.package])}
											class="min-h-11 rounded border border-[#EF4444]/40 bg-[#0B0F14] px-2.5 py-1 text-xs text-[#FCA5A5] disabled:opacity-40"
										>
											Remove
										</button>
									{/if}
								</td>
							</tr>
						{/each}
					</tbody>
				</table>
			</div>
		{/if}
	{:else if activeTab === 'search'}
		{#if searchResults.length === 0}
			<StatePanel kind="empty" title="No repository results" message="Enter a package keyword above and click Search Repository." />
		{:else}
			<div class="rounded-md border border-[#263244] bg-[#121821] overflow-x-auto">
				<table class="w-full text-left text-sm">
					<thead class="border-b border-[#263244] bg-[#0B0F14]/60 text-xs text-[#9FB0C3]">
						<tr>
							<th class="px-4 py-3 font-medium">Package</th>
							<th class="px-4 py-3 font-medium">Description</th>
							<th class="px-4 py-3 font-medium">Action</th>
						</tr>
					</thead>
					<tbody class="divide-y divide-[#263244]">
						{#each searchResults as pkg}
							<tr class="hover:bg-[#192230]/50">
								<td class="px-4 py-2.5 font-mono text-xs text-[#E6EDF3]">{pkg.package}</td>
								<td class="px-4 py-2.5 text-xs text-[#9FB0C3]">{pkg.summary}</td>
								<td class="px-4 py-2.5">
									{#if authState.user?.role === 'admin'}
										<button
											type="button"
											disabled={busy}
											onclick={() => handleAptAction('install', [pkg.package])}
											class="min-h-11 rounded bg-[#22D3EE] px-3 py-1 text-xs font-semibold text-[#0B0F14] disabled:opacity-40"
										>
											Install
										</button>
									{/if}
								</td>
							</tr>
						{/each}
					</tbody>
				</table>
			</div>
		{/if}
	{:else}
		{#if upgradable.length === 0}
			<StatePanel kind="empty" title="System up to date" message="No upgradable APT packages detected." />
		{:else}
			<div class="rounded-md border border-[#263244] bg-[#121821] divide-y divide-[#263244]">
				{#each upgradable as pkg}
					<div class="flex items-center justify-between gap-3 px-4 py-3">
						<div>
							<div class="font-mono text-xs font-semibold text-[#E6EDF3]">{pkg.package}</div>
							<div class="font-mono text-xs text-[#9FB0C3]">{pkg.details}</div>
						</div>
						{#if authState.user?.role === 'admin'}
							<button
								type="button"
								disabled={busy}
								onclick={() => handleAptAction('upgrade', [pkg.package])}
								class="min-h-11 rounded bg-[#22D3EE] px-3 py-1 text-xs font-semibold text-[#0B0F14]"
							>
								Upgrade
							</button>
						{/if}
					</div>
				{/each}
			</div>
		{/if}
	{/if}
</AppShell>
