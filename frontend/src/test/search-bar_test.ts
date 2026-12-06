import {SearchaliciousBar} from '../search-bar';

import {fixture, assert, expect} from '@open-wc/testing';
import {html} from 'lit/static-html.js';

suite('searchalicious-bar', () => {
  test('is defined', () => {
    const el = document.createElement('searchalicious-bar');
    assert.instanceOf(el, SearchaliciousBar);
  });

  test('renders with default values', async () => {
    const el = await fixture(html` <searchalicious-bar></searchalicious-bar>`);
    assert.shadowDom.equal(
      el,
      `
      <div class="search-bar" part="wrapper">
        <input
          class="search-input"
          autocomplete="off"
          role="combobox"
          aria-autocomplete="list"
          aria-expanded="false"
          name="q"
          part="input"
          placeholder="Search..."
          type="text"
        >
        </div>
      </div>
    `
    );
    const input = el.shadowRoot!.querySelector('input');
    expect(input).to.have.value('');
    const bar = el as SearchaliciousBar;
    assert.equal(bar.query, '');
    assert.equal(bar.index, undefined);
  });

  test('renders with custom attributes', async () => {
    const el = await fixture(
      html` <searchalicious-bar
        placeholder="Try it !"
        index="foo"
      ></searchalicious-bar>`
    );
    //const input = (el.getElementsByTagName('input')[0] as HTMLInputElement);
    //assert.equal(input.value, 'fixme');
    assert.shadowDom.equal(
      el,
      `
       <div class="search-bar" part="wrapper">
          <input
            autocomplete="off"
            name="q"
            role="combobox"
            aria-autocomplete="list"
            aria-expanded="false"
            class="search-input"
            part="input"
            placeholder="Try it !"
            type="text"
          >
        </div>
    `
    );
    const bar = el as SearchaliciousBar;
    assert.equal(bar.query, '');
    assert.equal(bar.index, 'foo');
  });

  test('text input in query', async () => {
    const el = await fixture(html` <searchalicious-bar></searchalicious-bar>`);
    const input = el.shadowRoot!.querySelector('input');
    input!.value = 'test';
    input!.dispatchEvent(new Event('input'));
    const bar = el as SearchaliciousBar;
    assert.equal(bar.query, 'test');
  });

  test('_searchUrl computation', async () => {
    const el = await fixture(
      html` <searchalicious-bar index="foo"></searchalicious-bar>`
    );
    const input = el.shadowRoot!.querySelector('input');
    input!.value = 'test';
    input!.dispatchEvent(new Event('input'));
    const bar = el as SearchaliciousBar;
    const searchParams = (bar as any)['_searchUrl']();
    assert.equal(searchParams.searchUrl, '/search');
    console.log(searchParams.params);
    assert.deepEqual(searchParams.params, {
      boost_phrase: false,
      index_id: 'foo',
      langs: ['en'],
      page_size: '10',
      q: 'test',
    });
    assert.equal(
      (bar as any)._paramsToQueryStr(searchParams.params),
      'index_id=foo&langs=en&page_size=10&q=test'
    );
  });

  test('_searchUrl computation boost phrase', async () => {
    const el = await fixture(
      html` <searchalicious-bar index="foo" boost-phrase></searchalicious-bar>`
    );
    const input = el.shadowRoot!.querySelector('input');
    input!.value = 'test';
    input!.dispatchEvent(new Event('input'));
    const bar = el as SearchaliciousBar;
    const searchParams = (bar as any)['_searchUrl']();
    assert.equal(searchParams.searchUrl, '/search');
    assert.deepEqual(searchParams.params, {
      boost_phrase: true,
      index_id: 'foo',
      langs: ['en'],
      page_size: '10',
      q: 'test',
    });
    // not present in search query string
    assert.equal(
      (bar as any)._paramsToQueryStr(searchParams.params),
      'boost_phrase=true&index_id=foo&langs=en&page_size=10&q=test'
    );
  });

  test('submitSuggestion resets facets on direct text submit', async () => {
    // create search bar qnad get it
    const el = await fixture(html` <searchalicious-bar></searchalicious-bar>`);
    const bar = el as SearchaliciousBar;

    let resetFacetsCalled = false;
    const originalResetFacets = (bar as any).resetFacets.bind(bar);
    (bar as any).resetFacets = (launchSearch: boolean) => {
      resetFacetsCalled = true;
      assert.equal(launchSearch, false);
      originalResetFacets(launchSearch);
    };

    // mock search API
    (bar as any).search = () => {};

    // mimic option selection
    (bar as any).selectedOption = {
      value: 'categories:pastas',
      label: 'categories:pastas',
      id: '--direct-suggestion--categories:pastas',
      input: 'categories:pastas',
    };
    bar.submitSuggestion(false);

    assert.isTrue(
      resetFacetsCalled,
      'resetFacets should be called when submitting a non-suggestion query'
    );
    assert.equal(bar.query, 'categories:pastas');
  });

  test('ignores the suggestions of an input that is not the current one', async () => {
    const el = await fixture(html` <searchalicious-bar></searchalicious-bar>`);
    const bar = el as any;
    // run the debounced function right away, do not really search
    bar.debounce = (func: () => void) => func();
    bar.search = () => {};

    // one pending answer per typed value
    const resolvers: Record<string, (options: any[]) => void> = {};
    bar.getSuggestions = (value: string) =>
      new Promise((resolve) => {
        resolvers[value] = resolve;
      });
    const option = (id: string) => ({id, value: id, label: id, input: 'x'});

    bar.handleInput('mi');
    bar.handleInput('milk');
    // the answer for "milk" comes first, the one for "mi" arrives late
    resolvers['milk']([option('milk')]);
    await Promise.resolve();
    resolvers['mi']([option('mi')]);
    await new Promise((resolve) => setTimeout(resolve));

    assert.deepEqual(
      bar.options.map((o: any) => o.id),
      ['milk']
    );
  });
});
