<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import AppShell from '$lib/components/AppShell.svelte';
	import StatePanel from '$lib/components/StatePanel.svelte';
	import { apiFetch } from '$lib/api';
	import { formatBytes } from '$lib/format';
	import { authState } from '$lib/stores/auth.svelte';

	interface FileRoot {
		path: string;
		name: string;
		exists: boolean;
	}

	interface FileEntry {
		name: string;
		path: string;
		is_dir: boolean;
		is_symlink: boolean;
		size_bytes: number;
		mode: string;
		modified_at: string;
	}

	let loading = $state(true);
	let error = $state('');
	let feedback = $state('');
	let roots = $state<FileRoot[]>([]);
	let currentPath = $state('');
	let parentPath = $state<string | null>(null);
	let entries = $state<FileEntry[]>([]);
	let newFolderName = $state('');
	let renameTarget = $state<FileEntry | null>(null);
	let renameValue = $state('');
	let preview = $state<{ path: string; content: string; truncated: boolean } | null>(null);
	let uploading = $state(false);

	const canWrite = $derived(authState.user?.role === 'admin' || authState.user?.role === 'operator');

	async function browse(path: string) {
		loading = true;
		error = '';
		preview = null;
		try {
			const res = await apiFetch<{ path: string; parent: string | null; entries: FileEntry[] }>(
				`/files/list?path=${encodeURIComponent(path)}`
			);
			currentPath = res.path;
			parentPath = res.parent;
			entries = res.entries;
		} catch (err) {
			error = err instanceof Error ? err.message : 'Unable to read directory.';
		} finally {
			loading = false;
		}
	}

	async function loadRoots() {
		loading = true;
		error = '';
		try {
			const res = await apiFetch<{ items: FileRoot[] }>('/files/roots');
			roots = res.items;
			const firstAvailable = roots.find((r) => r.exists) ?? roots[0];
			if (firstAvailable) {
				await browse(firstAvailable.path);
			} else {
				loading = false;
			}
		} catch (err) {
			error = err instanceof Error ? err.message : 'Unable to fetch allowed roots.';
			loading = false;
		}
	}

	async function handleMkdir(event: SubmitEvent) {
		event.preventDefault();
		if (!currentPath || !newFolderName.trim()) return;
		feedback = '';
		try {
			await apiFetch('/files/mkdir', {
				method: 'POST',
				body: JSON.stringify({ parent: currentPath, name: newFolderName.trim() })
			});
			newFolderName = '';
			feedback = 'Directory created.';
			await browse(currentPath);
		} catch (err) {
			feedback = err instanceof Error ? err.message : 'Unable to create directory.';
		}
	}

	async function handleUpload(event: Event) {
		const input = event.target as HTMLInputElement;
		const file = input.files?.[0];
		if (!file || !currentPath) return;
		uploading = true;
		feedback = '';
		try {
			const form = new FormData();
			form.append('path', currentPath);
			form.append('file', file);
			await apiFetch('/files/upload', { method: 'POST', body: form });
			feedback = `Uploaded ${file.name}.`;
			await browse(currentPath);
		} catch (err) {
			feedback = err instanceof Error ? err.message : 'Upload failed.';
		} finally {
			uploading = false;
			input.value = '';
		}
	}

	async function handleRenameSubmit(event: SubmitEvent) {
		event.preventDefault();
		if (!renameTarget || !renameValue.trim()) return;
		feedback = '';
		try {
			await apiFetch('/files/rename', {
				method: 'POST',
				body: JSON.stringify({ path: renameTarget.path, new_name: renameValue.trim() })
			});
			renameTarget = null;
			renameValue = '';
			feedback = 'Entry renamed.';
			await browse(currentPath);
		} catch (err) {
			feedback = err instanceof Error ? err.message : 'Rename failed.';
		}
	}

	async function handleDelete(entry: FileEntry) {
		feedback = '';
		try {
			await apiFetch(`/files?path=${encodeURIComponent(entry.path)}`, { method: 'DELETE' });
			feedback = `Deleted ${entry.name}.`;
			await browse(currentPath);
		} catch (err) {
			feedback = err instanceof Error ? err.message : 'Delete failed.';
		}
	}

	async function openPreview(entry: FileEntry) {
		feedback = '';
		try {
			preview = await apiFetch<{ path: string; content: string; truncated: boolean }>(
				`/files/preview?path=${encodeURIComponent(entry.path)}`
			);
		} catch (err) {
			feedback = err instanceof Error ? err.message : 'Preview unavailable for this file.';
		}
	}

	onMount(async () => {
		const status = await authState.refresh();
		if (!status?.authenticated) {
			goto('/login');
			return;
		}
		await loadRoots();
	});
</script>

<svelte:window
	onkeydown={(e) => {
		if (e.key === 'Escape') {
			renameTarget = null;
			preview = null;
		}
	}}
/>

<AppShell title="File Manager" subtitle="Browse, transfer, rename, and inspect files inside configured safe roots.">
	<!-- Root selector bar -->
	<div class="flex flex-wrap items-center justify-between gap-3 rounded-md border border-[#263244] bg-[#121821] p-4">
		<div class="flex flex-wrap items-center gap-2">
			{#each roots as root}
				<button
					type="button"
					disabled={!root.exists}
					onclick={() => browse(root.path)}
					class="min-h-11 rounded border px-3 py-1.5 font-mono text-xs {currentPath.startsWith(root.path)
						? 'border-[#22D3EE] bg-[#192230] text-[#E6EDF3]'
						: 'border-[#263244] bg-[#0B0F14] text-[#9FB0C3]'} disabled:opacity-40"
				>
					{root.path}
				</button>
			{/each}
		</div>

		{#if canWrite && currentPath}
			<label class="inline-flex min-h-11 items-center rounded bg-[#22D3EE] px-4 py-2 text-xs font-semibold text-[#0B0F14] hover:bg-[#22D3EE]/90">
				<span>{uploading ? 'Uploading...' : 'Upload File'}</span>
				<input type="file" onchange={handleUpload} disabled={uploading} class="sr-only" />
			</label>
		{/if}
	</div>

	{#if currentPath}
		<div class="flex flex-wrap items-center justify-between gap-3 rounded-md border border-[#263244] bg-[#121821] px-4 py-3">
			<div class="flex items-center gap-3 min-w-0">
				{#if parentPath}
					<button
						type="button"
						onclick={() => parentPath && browse(parentPath)}
						class="min-h-11 rounded border border-[#263244] bg-[#0B0F14] px-3 py-1.5 text-xs text-[#E6EDF3] hover:border-[#22D3EE]"
					>
						Up
					</button>
				{/if}
				<span class="font-mono text-xs text-[#E6EDF3] truncate">{currentPath}</span>
			</div>

			{#if canWrite}
				<form onsubmit={handleMkdir} class="flex items-center gap-2">
					<label for="new-dir" class="sr-only">New directory name</label>
					<input
						id="new-dir"
						type="text"
						bind:value={newFolderName}
						placeholder="New folder name"
						class="min-h-11 rounded border border-[#263244] bg-[#0B0F14] px-3 py-1.5 text-xs text-[#E6EDF3]"
					/>
					<button
						type="submit"
						class="min-h-11 rounded border border-[#263244] bg-[#192230] px-3 py-1.5 text-xs font-medium text-[#E6EDF3] hover:border-[#22D3EE]"
					>
						Create Folder
					</button>
				</form>
			{/if}
		</div>
	{/if}

	{#if feedback}
		<div role="status" class="rounded border border-[#22D3EE]/40 bg-[#121821] px-4 py-3 text-sm text-[#E6EDF3]">
			{feedback}
		</div>
	{/if}

	{#if renameTarget}
		<form
			onsubmit={handleRenameSubmit}
			class="flex flex-wrap items-center gap-3 rounded-md border border-[#22D3EE]/60 bg-[#121821] p-4"
		>
			<label for="rename-input" class="text-xs font-medium text-[#E6EDF3]">
				Rename <span class="font-mono text-[#22D3EE]">{renameTarget.name}</span> to:
			</label>
			<input
				id="rename-input"
				type="text"
				bind:value={renameValue}
				required
				class="min-h-11 flex-1 rounded border border-[#263244] bg-[#0B0F14] px-3 py-1.5 text-sm text-[#E6EDF3]"
			/>
			<button
				type="submit"
				class="min-h-11 rounded bg-[#22D3EE] px-4 py-1.5 text-xs font-semibold text-[#0B0F14]"
			>
				Save Name
			</button>
			<button
				type="button"
				onclick={() => (renameTarget = null)}
				class="min-h-11 rounded border border-[#263244] px-3 py-1.5 text-xs text-[#9FB0C3]"
			>
				Cancel
			</button>
		</form>
	{/if}

	{#if preview}
		<section class="rounded-md border border-[#263244] bg-[#121821] p-4 space-y-2">
			<div class="flex items-center justify-between gap-2">
				<h2 class="font-mono text-xs font-semibold text-[#22D3EE] truncate">Preview: {preview.path}</h2>
				<button
					type="button"
					onclick={() => (preview = null)}
					class="min-h-11 rounded border border-[#263244] px-3 py-1 text-xs text-[#E6EDF3]"
				>
					Close
				</button>
			</div>
			{#if preview.truncated}
				<p class="text-xs text-[#F59E0B]">Showing first 128 KB only.</p>
			{/if}
			<pre class="max-h-72 overflow-auto rounded bg-[#0B0F14] p-3 font-mono text-xs text-[#E6EDF3] whitespace-pre-wrap">{preview.content}</pre>
		</section>
	{/if}

	{#if loading}
		<StatePanel kind="loading" title="Reading directory" message="Scanning filesystem entries..." />
	{:else if error}
		<StatePanel kind="error" title="Directory error" message={error} actionLabel="Reload Roots" onAction={loadRoots} />
	{:else if entries.length === 0}
		<StatePanel kind="empty" title="Empty directory" message="No files or subdirectories in this location." />
	{:else}
		<div class="rounded-md border border-[#263244] bg-[#121821] overflow-x-auto">
			<table class="w-full text-left text-sm">
				<thead class="border-b border-[#263244] bg-[#0B0F14]/60 text-xs text-[#9FB0C3]">
					<tr>
						<th class="px-4 py-3 font-medium">Name</th>
						<th class="px-4 py-3 font-medium">Mode</th>
						<th class="px-4 py-3 font-medium">Size</th>
						<th class="px-4 py-3 font-medium">Actions</th>
					</tr>
				</thead>
				<tbody class="divide-y divide-[#263244]">
					{#each entries as entry}
						<tr class="hover:bg-[#192230]/50">
							<td class="px-4 py-2.5 font-mono text-xs">
								{#if entry.is_dir}
									<button
										type="button"
										onclick={() => browse(entry.path)}
										class="min-h-11 text-left font-semibold text-[#22D3EE] hover:underline"
									>
										[DIR] {entry.name}
									</button>
								{:else}
									<span class="text-[#E6EDF3]">{entry.name}</span>
								{/if}
							</td>
							<td class="px-4 py-2.5 font-mono text-xs text-[#9FB0C3]">{entry.mode}</td>
							<td class="px-4 py-2.5 font-mono text-xs text-[#9FB0C3]">
								{entry.is_dir ? '-' : formatBytes(entry.size_bytes)}
							</td>
							<td class="px-4 py-2.5">
								<div class="flex flex-wrap items-center gap-2">
									{#if !entry.is_dir}
										<button
											type="button"
											onclick={() => openPreview(entry)}
											class="min-h-11 rounded border border-[#263244] bg-[#0B0F14] px-2.5 py-1 text-xs text-[#E6EDF3]"
										>
											Inspect
										</button>
										<a
											href={`/api/v1/files/download?path=${encodeURIComponent(entry.path)}`}
											class="inline-flex min-h-11 items-center rounded border border-[#263244] bg-[#0B0F14] px-2.5 py-1 text-xs text-[#E6EDF3]"
										>
											Download
										</a>
									{/if}
									{#if canWrite}
										<button
											type="button"
											onclick={() => {
												renameTarget = entry;
												renameValue = entry.name;
											}}
											class="min-h-11 rounded border border-[#263244] bg-[#0B0F14] px-2.5 py-1 text-xs text-[#E6EDF3]"
										>
											Rename
										</button>
										<button
											type="button"
											onclick={() => handleDelete(entry)}
											class="min-h-11 rounded border border-[#EF4444]/40 bg-[#0B0F14] px-2.5 py-1 text-xs text-[#FCA5A5]"
										>
											Delete
										</button>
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
