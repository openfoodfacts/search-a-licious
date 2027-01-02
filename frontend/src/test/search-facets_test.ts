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

const carrefour = {
  id: 'fr:carrefour',
  text: 'Carrefour',
  name: 'Carrefour',
  input: 'carr',
  taxonomy_name: 'stores',
};

// a field with prefixed values, and one without
const cases = [
  {
    term: oliveOils,
    key: 'en:milks',
    title: 'keeps its language prefix',
    filter: 'categories:"en:olive-oils"',
  },
  {
    term: carrefour,
    key: 'Tesco',
    title: 'loses its prefix if the values of the facet have none',
    filter: 'stores:carrefour',
  },
];

suite('filters coming from taxonomy suggestions', () => {
  const originalFetch = window.fetch;

  teardown(() => {
    window.fetch = originalFetch;
  });

  for (const {term, key, title, filter} of cases) {
    const facets = async () => {
      const el = (await fixture(html`
        <searchalicious-facets>
          <searchalicious-facet-terms
            name=${term.taxonomy_name}
            show-other
          ></searchalicious-facet-terms>
        </searchalicious-facets>
      `)) as SearchaliciousFacets;
      const facet = el.querySelector(
        'searchalicious-facet-terms'
      ) as SearchaliciousTermsFacet;
      // do not launch a search, we only look at the filter
      facet._launchSearch = async () => {};
      facet.infos = {
        name: term.taxonomy_name,
        items: [
          {key, name: key, count: 1, selected: false},
          {key: '--other--', name: 'Other', count: 1, selected: false},
        ],
      } as unknown as SearchaliciousTermsFacet['infos'];
      await facet.updateComplete;
      return {el, facet};
    };

    test(`a term added to a facet ${title}`, async () => {
      const {facet} = await facets();
      facet.terms = [term];
      await facet.updateComplete;

      const autocomplete = facet.shadowRoot!.querySelector(
        'searchalicious-autocomplete'
      ) as SearchaliciousAutocomplete;
      autocomplete.onClick(autocomplete.options[0])();

      assert.equal(facet.searchFilter(), filter);
    });

    test(`a suggestion of the search bar ${title}`, async () => {
      window.fetch = (async () =>
        new Response(JSON.stringify({options: [term]}))) as typeof window.fetch;
      const {el, facet} = await facets();
      const suggester = (await fixture(
        html`<searchalicious-taxonomy-suggest
          taxonomies=${term.taxonomy_name}
        ></searchalicious-taxonomy-suggest>`
      )) as SearchaliciousTaxonomySuggester;
      suggester.searchCtl = {
        langs: 'en',
        relatedFacets: () => [el],
      } as unknown as SearchaliciousSearchInterface;

      const [suggestion] = await suggester.getSuggestions(term.input);
      await suggester.selectSuggestion(suggestion);

      assert.equal(facet.searchFilter(), filter);
    });

    test(`a term added after a search without results ${title}`, async () => {
      const {el, facet} = await facets();
      // the API only returns the selected values, without a count
      for (const selected of ['Typed text', 'en:typed-id']) {
        facet.infos = {
          name: term.taxonomy_name,
          items: [{key: selected, name: selected, count: null, selected: true}],
        } as unknown as SearchaliciousTermsFacet['infos'];
        await facet.updateComplete;
        facet.reset(false);
        el.selectTermByTaxonomy(term.taxonomy_name, term.id);
        assert.equal(facet.searchFilter(), filter);
      }
    });
  }
});
