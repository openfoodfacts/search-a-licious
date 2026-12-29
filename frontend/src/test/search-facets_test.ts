// registers the elements
import '../search-autocomplete';
import '../search-facets';
import '../search-suggester';
import type {
  SearchaliciousFacets,
  SearchaliciousTermsFacet,
} from '../search-facets';
import type {SearchaliciousAutocomplete} from '../search-autocomplete';
import type {SearchaliciousTaxonomySuggester} from '../search-suggester';
import {SearchaliciousSearchInterface} from '../interfaces/search-ctl-interfaces';

import {fixture, assert} from '@open-wc/testing';
import {html} from 'lit/static-html.js';

const oliveOils = {
  id: 'en:olive-oils',
  text: 'Olive oils',
  name: 'Olive oils',
  input: 'olive',
  taxonomy_name: 'categories',
};

suite('filters coming from taxonomy suggestions', () => {
  const originalFetch = window.fetch;

  setup(() => {
    window.fetch = (async () =>
      new Response(
        JSON.stringify({options: [oliveOils]})
      )) as typeof window.fetch;
  });

  teardown(() => {
    window.fetch = originalFetch;
  });

  const facets = async () =>
    (await fixture(html`
      <searchalicious-facets>
        <searchalicious-facet-terms
          name="categories"
          show-other
        ></searchalicious-facet-terms>
      </searchalicious-facets>
    `)) as SearchaliciousFacets;

  const termsFacet = (el: SearchaliciousFacets) =>
    el.querySelector('searchalicious-facet-terms') as SearchaliciousTermsFacet;

  test('a term added to a facet keeps its language prefix', async () => {
    const facet = termsFacet(await facets());
    // do not launch a search, we only look at the filter
    facet._launchSearch = async () => {};
    facet.infos = {
      name: 'categories',
      items: [{key: 'en:milks', name: 'Milks', count: 1, selected: false}],
    } as unknown as SearchaliciousTermsFacet['infos'];
    facet.terms = [oliveOils];
    await facet.updateComplete;

    const autocomplete = facet.shadowRoot!.querySelector(
      'searchalicious-autocomplete'
    ) as SearchaliciousAutocomplete;
    autocomplete.onClick(autocomplete.options[0])();

    assert.equal(facet.searchFilter(), 'categories:"en:olive-oils"');
  });

  test('a suggestion of the search bar keeps its language prefix', async () => {
    const el = await facets();
    const suggester = (await fixture(
      html`<searchalicious-taxonomy-suggest
        taxonomies="categories"
      ></searchalicious-taxonomy-suggest>`
    )) as SearchaliciousTaxonomySuggester;
    suggester.searchCtl = {
      langs: 'en',
      relatedFacets: () => [el],
    } as unknown as SearchaliciousSearchInterface;

    const [suggestion] = await suggester.getSuggestions('olive');
    await suggester.selectSuggestion(suggestion);

    assert.equal(termsFacet(el).searchFilter(), 'categories:"en:olive-oils"');
  });
});
