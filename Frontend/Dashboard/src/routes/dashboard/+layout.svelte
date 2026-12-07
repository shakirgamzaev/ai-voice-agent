<script lang="ts">
	import { Inbox, LibraryBig, ShieldCheck, Palette, Blocks, CreditCard } from '@lucide/svelte';
	import OrgNameDropDown from './OrgNameDropDown.svelte';
	import LeftSideSection, { type SectionLinkProps } from './LeftSideSection.svelte';
	import type { LayoutProps } from './$types';
	import OrgDetailOverlay from './OrganizationDetail/OrgDetailOverlay.svelte';
	import { setContext } from 'svelte';
	
	let { children, data }: LayoutProps = $props();
	const dashboardPrefix = '/dashboard';
	const orgDetailOverlay = $state({isShown: false})
	setContext("orgOverlay", orgDetailOverlay)

	const customerSupportLinks: SectionLinkProps[] = [
		{ icon: Inbox, text: 'Conversations', href: `${dashboardPrefix}/conversations` },
		{ icon: LibraryBig, text: 'Knowledge Base', href: `${dashboardPrefix}/knowledge-base` }
	];
	const configurationLinks: SectionLinkProps[] = [
		{
			icon: Palette,
			text: 'Widget Customization',
			href: `${dashboardPrefix}/widget-customization`
		},
		{ icon: Blocks, text: 'Integrations', href: `${dashboardPrefix}/integrations` },
		{ icon: ShieldCheck, text: 'Voice Assistant', href: `${dashboardPrefix}/voice-assistant` }
	];
	const accountLinks: SectionLinkProps[] = [
		{ icon: CreditCard, text: 'Plans & Billing', href: `${dashboardPrefix}/billing` }
	];
</script>

<main class="grid h-dvh grid-cols-[18.3rem_2px_1fr]">
	<!--Left section, (wraps all dashboard routes)-->
	<div class="flex flex-col gap-8 p-2.5">
		
		<OrgNameDropDown organizationName={data.organization.name} userName={data.user.name} email={data.user.email} role={data.role}></OrgNameDropDown>

		<LeftSideSection title="Customer support" links={customerSupportLinks}></LeftSideSection>

		<LeftSideSection title="Configuration" links={configurationLinks}></LeftSideSection>

		<LeftSideSection title="Account" links={accountLinks}></LeftSideSection>
	</div>
	<div class="bg-gray-200"></div>

	<!-- Right section where each custom route is displayed -->
	<div>
		{@render children()}
	</div>
</main>
{#if orgDetailOverlay.isShown}
	<OrgDetailOverlay organization={data.organization} role={data.role}></OrgDetailOverlay>
{/if}

