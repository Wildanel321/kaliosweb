<script lang="ts">
	import { page } from '$app/state';
	import { goto } from '$app/navigation';
	import { authState } from '$lib/stores/auth.svelte';
	import type { Snippet } from 'svelte';

	interface NavItem {
		href: string;
		label: string;
		code: string;
	}

	const NAV_ITEMS: NavItem[] = [
		{ href: '/', label: 'Dashboard', code: 'MON' },
		{ href: '/terminal', label: 'Terminal', code: 'PTY' },
		{ href: '/tools', label: 'Tools Center', code: 'TLS' },
		{ href: '/files', label: 'File Manager', code: 'FS' },
		{ href: '/processes', label: 'Process Manager', code: 'PID' },
		{ href: '/services', label: 'Service Manager', code: 'SVC' },
		{ href: '/network', label: 'Network Center', code: 'NET' },
		{ href: '/packages', label: 'Package Manager', code: 'APT' },
		{ href: '/docker', label: 'Docker Labs', code: 'DOC' },
		{ href: '/audit', label: 'Activity Logs', code: 'LOG' },
		{ href: '/settings', label: 'Settings', code: 'CFG' }
	];

	let { title, subtitle, children }: { title: string; subtitle?: string; children: Snippet } = $props();
	let mobileOpen = $state(false);

	function isActive(href: string): boolean {
		const path = page.url.pathname;
		if (href === '/') return path === '/';
		return path === href || path.startsWith(`${href}/`);
	}

	async function handleSignOut() {
		await authState.logout();
		goto('/login');
	}

	function handleKeydown(event: KeyboardEvent) {
		if (event.key === 'Escape' && mobileOpen) {
			mobileOpen = false;
		}
	}
</script>

<svelte:window onkeydown={handleKeydown} />

<div class="min-h-screen bg-[#0B0F14] text-[#E6EDF3] lg:grid lg:grid-cols-[240px_1fr]">
	<!-- Mobile top bar -->
	<header class="flex items-center justify-between border-b border-[#263244] bg-[#121821] px-4 py-3 lg:hidden">
		<div class="flex items-center gap-2.5">
			<span class="inline-flex h-8 w-8 items-center justify-center rounded border border-[#22D3EE]/50 bg-[#0B0F14] font-mono text-xs font-semibold text-[#22D3EE]">
				KW
			</span>
			<span class="font-semibold tracking-tight">KaliWebOS</span>
		</div>
		<button
			type="button"
			aria-expanded={mobileOpen}
			aria-controls="mobile-nav-drawer"
			onclick={() => (mobileOpen = !mobileOpen)}
			class="inline-flex min-h-11 items-center gap-2 rounded border border-[#263244] bg-[#192230] px-3 py-2 text-sm font-medium text-[#E6EDF3]"
		>
			<span>{mobileOpen ? 'Close' : 'Menu'}</span>
		</button>
	</header>

	<!-- Sidebar navigation -->
	<aside
		id="mobile-nav-drawer"
		class="{mobileOpen ? 'flex' : 'hidden'} fixed inset-y-0 left-0 z-40 w-64 flex-col border-r border-[#263244] bg-[#121821] lg:static lg:flex lg:w-auto"
	>
		<div class="flex items-center justify-between border-b border-[#263244] px-4 py-4">
			<a href="/" class="flex items-center gap-3 text-[#E6EDF3] no-underline">
				<span class="inline-flex h-9 w-9 items-center justify-center rounded border border-[#22D3EE]/50 bg-[#0B0F14] font-mono text-sm font-semibold text-[#22D3EE]">
					KW
				</span>
				<div>
					<div class="text-sm font-semibold leading-tight">KaliWebOS</div>
					<div class="text-xs text-[#9FB0C3]">Control Plane</div>
				</div>
			</a>
			{#if mobileOpen}
				<button
					type="button"
					onclick={() => (mobileOpen = false)}
					class="inline-flex min-h-11 min-w-11 items-center justify-center rounded border border-[#263244] text-sm text-[#9FB0C3] lg:hidden"
					aria-label="Close navigation menu"
				>
					Esc
				</button>
			{/if}
		</div>

		<nav aria-label="Primary navigation" class="flex-1 overflow-y-auto p-3 space-y-1">
			{#each NAV_ITEMS as item}
				<a
					href={item.href}
					onclick={() => (mobileOpen = false)}
					class="flex min-h-11 items-center gap-3 rounded px-3 py-2 text-sm font-medium transition-colors {isActive(item.href)
						? 'border border-[#22D3EE]/40 bg-[#192230] text-[#E6EDF3]'
						: 'border border-transparent text-[#9FB0C3] hover:bg-[#192230]/60 hover:text-[#E6EDF3]'}"
				>
					<span class="font-mono text-[11px] {isActive(item.href) ? 'text-[#22D3EE]' : 'text-[#9FB0C3]'}">
						{item.code}
					</span>
					<span>{item.label}</span>
				</a>
			{/each}
		</nav>

		<div class="border-t border-[#263244] p-3 space-y-2">
			{#if authState.user}
				<div class="rounded border border-[#263244] bg-[#0B0F14] px-3 py-2">
					<div class="text-sm font-medium text-[#E6EDF3] truncate">{authState.user.username}</div>
					<div class="font-mono text-xs text-[#22D3EE]">{authState.user.role}</div>
				</div>
			{/if}
			<button
				type="button"
				onclick={handleSignOut}
				class="w-full min-h-11 rounded border border-[#263244] bg-[#192230] px-3 py-2 text-left text-sm font-medium text-[#E6EDF3] hover:border-[#EF4444]/60"
			>
				Sign out
			</button>
		</div>
	</aside>

	{#if mobileOpen}
		<button
			type="button"
			aria-label="Dismiss navigation overlay"
			onclick={() => (mobileOpen = false)}
			class="fixed inset-0 z-30 bg-black/60 lg:hidden"
		></button>
	{/if}

	<main class="min-w-0 p-4 sm:p-6 lg:p-8">
		<div class="mx-auto max-w-6xl space-y-6">
			<div class="border-b border-[#263244] pb-4">
				<h1 class="text-xl font-semibold tracking-tight text-[#E6EDF3] sm:text-2xl">{title}</h1>
				{#if subtitle}
					<p class="mt-1 text-sm text-[#9FB0C3]">{subtitle}</p>
				{/if}
			</div>
			{@render children()}
		</div>
	</main>
</div>
