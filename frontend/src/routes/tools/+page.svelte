<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import AppShell from '$lib/components/AppShell.svelte';
	import StatePanel from '$lib/components/StatePanel.svelte';
	import { apiFetch } from '$lib/api';
	import { authState } from '$lib/stores/auth.svelte';

	interface ToolItem {
		package: string;
		binary: string;
		name: string;
		category: string;
		summary: string;
		metapackage: boolean;
		installed: boolean;
		version: string | null;
	}

	let loading = $state(true);
	let error = $state('');
	let aptAvailable = $state(true);
	let categories = $state<string[]>([]);
	let items = $state<ToolItem[]>([]);
	let selectedCategory = $state('');
	let search = $state('');
	let filterInstalled = $state<'all' | 'installed' | 'missing'>('all');
	let busyPkg = $state<string | null>(null);
	let cmdOutput = $state<{ pkg: string; text: string; isError: boolean } | null>(null);

	async function loadTools() {
		loading = true;
		error = '';
		try {
			const params = new URLSearchParams();
			if (selectedCategory) params.set('category', selectedCategory);
			if (search.trim()) params.set('search', search.trim());
			if (filterInstalled === 'installed') params.set('installed', 'true');
			if (filterInstalled === 'missing') params.set('installed', 'false');

			const res = await apiFetch<{ apt_available: boolean; categories: string[]; items: ToolItem[] }>(
				`/tools?${params}`
			);
			aptAvailable = res.apt_available;
			categories = res.categories;
			items = res.items;
		} catch (err) {
			error = err instanceof Error ? err.message : 'Unable to query Kali tools.';
		} finally {
			loading = false;
		}
	}

	async function runToolOp(pkg: string, op: 'install' | 'remove') {
		busyPkg = pkg;
		cmdOutput = null;
		try {
			const res = await apiFetch<{ output: { stdout: string; stderr: string } }>(
				`/tools/${encodeURIComponent(pkg)}/${op}`,
				{ method: 'POST' }
			);
			cmdOutput = {
				pkg,
				text: res.output.stdout || `${op} completed for ${pkg}.`,
				isError: false
			};
			await loadTools();
		} catch (err) {
			cmdOutput = {
				pkg,
				text: err instanceof Error ? err.message : `Failed to ${op} ${pkg}.`,
				isError: true
			};
		} finally {
			busyPkg = null;
		}
	}

	onMount(async () => {
		const status = await authState.refresh();
		if (!status?.authenticated) {
			goto('/login');
			return;
		}
		await loadTools();
	});
</script>

<AppShell title="Tools Center" subtitle="Detect and manage Kali Linux security packages and metapackages via APT.">
	{#if !loading && !aptAvailable}
		<div role="status" class="rounded border border-[#F59E0B]/50 bg-[#F59E0B]/10 px-4 py-3 text-sm text-[#FDE68A]">
			dpkg-query was not detected on this host. Showing local binary detection only.
		</div>
	{/if}

	<form
		onsubmit={(e) => {
			e.preventDefault();
			loadTools();
		}}
		class="grid gap-3 rounded-md border border-[#263244] bg-[#121821] p-4 sm:grid-cols-4"
	>
		<div>
			<label for="tool-search" class="block text-xs font-medium text-[#9FB0C3] mb-1">Search Tool</label>
			<input
				id="tool-search"
				type="text"
				bind:value={search}
				placeholder="nmap, sqlmap, gobuster..."
				class="w-full min-h-11 rounded border border-[#263244] bg-[#0B0F14] px-3 py-2 text-sm text-[#E6EDF3]"
			/>
		</div>
		<div>
			<label for="tool-cat" class="block text-xs font-medium text-[#9FB0C3] mb-1">Category</label>
			<select
				id="tool-cat"
				bind:value={selectedCategory}
				class="w-full min-h-11 rounded border border-[#263244] bg-[#0B0F14] px-3 py-2 text-sm text-[#E6EDF3]"
			>
				<option value="">All categories</option>
				{#each categories as cat}
					<option value={cat}>{cat}</option>
				{/each}
			</select>
		</div>
		<div>
			<label for="tool-state" class="block text-xs font-medium text-[#9FB0C3] mb-1">Status</label>
			<select
				id="tool-state"
				bind:value={filterInstalled}
				class="w-full min-h-11 rounded border border-[#263244] bg-[#0B0F14] px-3 py-2 text-sm text-[#E6EDF3]"
			>
				<option value="all">All</option>
				<option value="installed">Installed</option>
				<option value="missing">Not installed</option>
			</select>
		</div>
		<div class="flex items-end">
			<button
				type="submit"
				class="w-full min-h-11 rounded bg-[#22D3EE] px-4 py-2 text-sm font-semibold text-[#0B0F14] hover:bg-[#22D3EE]/90"
			>
				Filter Tools
			</button>
		</div>
	</form>

	{#if cmdOutput}
		<div
			role={cmdOutput.isError ? 'alert' : 'status'}
			class="rounded-md border p-4 {cmdOutput.isError
				? 'border-[#EF4444]/50 bg-[#EF4444]/10'
				: 'border-[#10B981]/50 bg-[#10B981]/10'}"
		>
			<div class="text-xs font-mono font-semibold text-[#E6EDF3] mb-1">
				APT result for {cmdOutput.pkg}
			</div>
			<pre class="max-h-48 overflow-auto font-mono text-xs text-[#E6EDF3] whitespace-pre-wrap">{cmdOutput.text}</pre>
		</div>
	{/if}

	{#if loading}
		<StatePanel kind="loading" title="Scanning installed tools" message="Querying dpkg database for Kali packages..." />
	{:else if error}
		<StatePanel kind="error" title="Tools query failed" message={error} actionLabel="Retry" onAction={loadTools} />
	{:else if items.length === 0}
		<StatePanel
			kind="empty"
			title="No matching tools"
			message="Adjust your search query or category filter."
			actionLabel="Show All"
			onAction={() => {
				selectedCategory = '';
				search = '';
				filterInstalled = 'all';
				loadTools();
			}}
		/>
	{:else}
		<div class="grid gap-4 md:grid-cols-2">
			{#each items as tool}
				<article class="flex flex-col justify-between rounded-md border border-[#263244] bg-[#121821] p-4 gap-3">
					<div>
						<div class="flex items-start justify-between gap-2">
							<div>
								<h2 class="text-base font-semibold text-[#E6EDF3]">{tool.name}</h2>
								<p class="font-mono text-xs text-[#9FB0C3]">
									{tool.package} · {tool.category}
								</p>
							</div>
							<span
								class="rounded px-2 py-0.5 font-mono text-xs {tool.installed
									? 'bg-[#10B981]/15 text-[#10B981]'
									: 'bg-[#192230] text-[#9FB0C3]'}"
							>
								{tool.installed ? 'Installed' : 'Available'}
							</span>
						</div>
						<p class="mt-2 text-sm text-[#9FB0C3]">{tool.summary}</p>
						{#if tool.version}
							<p class="mt-1 font-mono text-xs text-[#9FB0C3]">Version: {tool.version}</p>
						{/if}
					</div>

					<div class="flex items-center justify-end gap-2 pt-2 border-t border-[#263244]">
						{#if authState.user?.role !== 'admin'}
							<span class="text-xs text-[#9FB0C3]">Admin role required to modify packages</span>
						{:else if tool.installed}
							<button
								type="button"
								disabled={busyPkg !== null}
								onclick={() => runToolOp(tool.package, 'remove')}
								class="min-h-11 rounded border border-[#EF4444]/50 bg-[#0B0F14] px-3 py-1.5 text-xs font-medium text-[#FCA5A5] hover:bg-[#EF4444]/10 disabled:opacity-40"
							>
								{busyPkg === tool.package ? 'Removing...' : 'Remove'}
							</button>
						{:else}
							<button
								type="button"
								disabled={busyPkg !== null}
								onclick={() => runToolOp(tool.package, 'install')}
								class="min-h-11 rounded bg-[#22D3EE] px-4 py-1.5 text-xs font-semibold text-[#0B0F14] hover:bg-[#22D3EE]/90 disabled:opacity-40"
							>
								{busyPkg === tool.package ? 'Installing...' : 'Install via APT'}
							</button>
						{/if}
					</div>
				</article>
			{/each}
		</div>
	{/if}
</AppShell>
