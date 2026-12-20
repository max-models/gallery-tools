// @ts-check
// The shared max-models docs setup (@max-models/maxpages): served at
// https://max-models.github.io/gallery-tools/.
import { defineDocs } from '@max-models/maxpages';

export default defineDocs({
	repo: 'gallery-tools',
	owner: 'max-models',
	title: 'gallery-tools',
	description: 'Galleries of computational studies: cached results and honest status boxes.',
	nav: [
		{ label: 'Guides', link: '/guides/new-gallery/' },
		{ label: 'Studies', link: '/studies/' },
	],
	sidebar: [
		{
			label: 'Guides',
			items: [
				{ label: 'Starting a gallery', slug: 'guides/new-gallery' },
				{ label: 'Adding a study', slug: 'guides/studies' },
				{ label: 'Publishing studies', slug: 'guides/publishing' },
				{ label: 'Cataloguing studies', slug: 'guides/catalogue' },
			],
		},
		{
			label: 'Studies',
			items: [{ autogenerate: { directory: 'studies' } }],
		},
	],
});
