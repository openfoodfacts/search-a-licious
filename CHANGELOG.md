# Changelog

## [2.2.0](https://github.com/openfoodfacts/search-a-licious/compare/v2.1.1...v2.2.0) (2027-01-02)


### Features

* chart points carry requested fields ([#655](https://github.com/openfoodfacts/search-a-licious/issues/655)) ([88d5e5b](https://github.com/openfoodfacts/search-a-licious/commit/88d5e5bc5b288e3b361e8220de23f292b0fab76f))
* **health:** expose the update daemon state on /metrics for Prometheus ([#656](https://github.com/openfoodfacts/search-a-licious/issues/656)) ([e52124f](https://github.com/openfoodfacts/search-a-licious/commit/e52124f7971cc71600e323ae3b8ffd6e27e7009c))
* **search:** allow configuring facet shard size ([#703](https://github.com/openfoodfacts/search-a-licious/issues/703)) ([3c18fcb](https://github.com/openfoodfacts/search-a-licious/commit/3c18fcb63e0176abe7ea79c69d1dcdde6acbb4c4))


### Bug Fixes

* **autocomplete:** rank exact matches before higher-scoring prefixes ([#692](https://github.com/openfoodfacts/search-a-licious/issues/692)) ([a9b4c6d](https://github.com/openfoodfacts/search-a-licious/commit/a9b4c6d8924526094810f119efbd00b6e0d7ca9b))
* **ci:** serialize gh-pages deployments in documentation workflow ([#672](https://github.com/openfoodfacts/search-a-licious/issues/672)) ([38a0b27](https://github.com/openfoodfacts/search-a-licious/commit/38a0b27bad615bbbb12db9f701e9c5ca158d7a19))
* **docker:** export the metrics of all Elasticsearch nodes ([#642](https://github.com/openfoodfacts/search-a-licious/issues/642)) ([6263ff2](https://github.com/openfoodfacts/search-a-licious/commit/6263ff2a8f84a025d227def3f8a9c5626d4eaf64))
* **docker:** limit the memory arenas of the API ([#644](https://github.com/openfoodfacts/search-a-licious/issues/644)) ([46e5a04](https://github.com/openfoodfacts/search-a-licious/commit/46e5a049fbc0d035878f184a737403a9ddca5b47))
* **search:** return requested nested object fields ([#494](https://github.com/openfoodfacts/search-a-licious/issues/494)) ([094802e](https://github.com/openfoodfacts/search-a-licious/commit/094802e4ebf6ec41c1578244597a0296b9465a74))

## [2.1.1](https://github.com/openfoodfacts/search-a-licious/compare/v2.1.0...v2.1.1) (2026-12-04)


### Bug Fixes

* **autocomplete:** keep the _source filter of the completion query ([#598](https://github.com/openfoodfacts/search-a-licious/issues/598)) ([98d4119](https://github.com/openfoodfacts/search-a-licious/commit/98d411944ccaa9d5ae261e4471213418e4320584))
* **ci:** deploy the exact commit and report the real status ([#608](https://github.com/openfoodfacts/search-a-licious/issues/608)) ([00c2926](https://github.com/openfoodfacts/search-a-licious/commit/00c29266df65c2bdc778ce7f04e643351f5d4382))
* **ci:** wait for Elasticsearch before syncing the scripts ([#620](https://github.com/openfoodfacts/search-a-licious/issues/620)) ([eef151b](https://github.com/openfoodfacts/search-a-licious/commit/eef151bdc2e0dc77220cd91c21aba1fb62365e2f))
* **frontend:** encode autocomplete requests and handle their failures ([#531](https://github.com/openfoodfacts/search-a-licious/issues/531)) ([286c464](https://github.com/openfoodfacts/search-a-licious/commit/286c4644967fe622cd8ea23de9ac651b419af346)), closes [#530](https://github.com/openfoodfacts/search-a-licious/issues/530)
* **frontend:** make suggestion lists keyboard and screen reader friendly ([#532](https://github.com/openfoodfacts/search-a-licious/issues/532)) ([e3a9287](https://github.com/openfoodfacts/search-a-licious/commit/e3a92873a636795afa46f19a5eb9cc1c6efd409e))
* **frontend:** translate remaining default texts and label pagination buttons ([#533](https://github.com/openfoodfacts/search-a-licious/issues/533)) ([2f2af07](https://github.com/openfoodfacts/search-a-licious/commit/2f2af07224318d1ff24d6dec213442535606e9ed))
* **health:** read the updater state under the index name ([#639](https://github.com/openfoodfacts/search-a-licious/issues/639)) ([db7419b](https://github.com/openfoodfacts/search-a-licious/commit/db7419bf5d55e6b6f0982ef728b0e12abd25628a))
* **search:** order results that tie by their id ([#589](https://github.com/openfoodfacts/search-a-licious/issues/589)) ([61b3eb9](https://github.com/openfoodfacts/search-a-licious/commit/61b3eb99a43a7d8ee40c656690873678af43c882))
* **updates:** read the product_updates stream and keep only food products ([#641](https://github.com/openfoodfacts/search-a-licious/issues/641)) ([da5179e](https://github.com/openfoodfacts/search-a-licious/commit/da5179e10d9c049b1fa849fba69f28d9ced21f4a))

## [2.1.0](https://github.com/openfoodfacts/search-a-licious/compare/v2.0.0...v2.1.0) (2026-11-24)


### Features

* force minor version bump ([#618](https://github.com/openfoodfacts/search-a-licious/issues/618)) ([d08fc4e](https://github.com/openfoodfacts/search-a-licious/commit/d08fc4e674149794de3a290f3aa54efd1b41f045))

## [2.0.0](https://github.com/openfoodfacts/search-a-licious/compare/v1.4.0...v2.0.0) (2026-11-24)


### ⚠ BREAKING CHANGES

* bump version to 2.0 ([#612](https://github.com/openfoodfacts/search-a-licious/issues/612))

### Features

* add devcontainer.json ([#336](https://github.com/openfoodfacts/search-a-licious/issues/336)) ([6f8c9e8](https://github.com/openfoodfacts/search-a-licious/commit/6f8c9e8ebf0ce444771e96a03a8318152eedc204))
* adding sub fields to object ([#271](https://github.com/openfoodfacts/search-a-licious/issues/271)) ([33368c7](https://github.com/openfoodfacts/search-a-licious/commit/33368c7d7c1e0ff086502c9ac5dc197d8ca741c0))
* Allow CORS access from all origins ([#289](https://github.com/openfoodfacts/search-a-licious/issues/289)) ([f91c59d](https://github.com/openfoodfacts/search-a-licious/commit/f91c59d37ac62272b763e746a3b66c7872b6d38a)), closes [#80](https://github.com/openfoodfacts/search-a-licious/issues/80)
* **api:** make the Elasticsearch request timeout configurable ([#602](https://github.com/openfoodfacts/search-a-licious/issues/602)) ([8d5c82e](https://github.com/openfoodfacts/search-a-licious/commit/8d5c82e08953f7dad7dfbafa305857fb4903a44c)), closes [#601](https://github.com/openfoodfacts/search-a-licious/issues/601)
* **backend:** improve status and error contract consistency ([#406](https://github.com/openfoodfacts/search-a-licious/issues/406)) ([247b9c4](https://github.com/openfoodfacts/search-a-licious/commit/247b9c4c313b3f6774efc0810c6f63b906e45c96))
* better import ([#228](https://github.com/openfoodfacts/search-a-licious/issues/228)) ([ab75a96](https://github.com/openfoodfacts/search-a-licious/commit/ab75a966884350216fbcbea21b02bc62a042b16c))
* bump version to 2.0 ([#612](https://github.com/openfoodfacts/search-a-licious/issues/612)) ([dd19f89](https://github.com/openfoodfacts/search-a-licious/commit/dd19f895b4694311870754c1907b3b2df476f6fd))
* **charts:** /chart endpoint for scatter charts over the whole result set ([#478](https://github.com/openfoodfacts/search-a-licious/issues/478)) ([fd99c12](https://github.com/openfoodfacts/search-a-licious/commit/fd99c1252feb2fe2f4b901f91607ebee066d7a4e))
* **charts:** optional y-axis on bar charts ([#476](https://github.com/openfoodfacts/search-a-licious/issues/476)) ([55afae9](https://github.com/openfoodfacts/search-a-licious/commit/55afae95cbc4e5646d003003a9ef936e58c31b62))
* **charts:** show translated names in bar charts ([#475](https://github.com/openfoodfacts/search-a-licious/issues/475)) ([021846f](https://github.com/openfoodfacts/search-a-licious/commit/021846f6811c51bdd46cf50a46f30e67df065d6e))
* enhanced completion ([#259](https://github.com/openfoodfacts/search-a-licious/issues/259)) ([5e05aef](https://github.com/openfoodfacts/search-a-licious/commit/5e05aef7d92e2a01272553f6fd530076912912c1))
* handling synonyms and text fields more efficiently ([#234](https://github.com/openfoodfacts/search-a-licious/issues/234)) ([f427a5e](https://github.com/openfoodfacts/search-a-licious/commit/f427a5e7a9bfa4c6d91153e1910018f818964b1f))
* more robust redis stream consumption to update products ([#555](https://github.com/openfoodfacts/search-a-licious/issues/555)) ([e199718](https://github.com/openfoodfacts/search-a-licious/commit/e199718a7105f2b706923d6ca34a005973d3cc33))
* new openfoodfacts configuration and supporting features ([#301](https://github.com/openfoodfacts/search-a-licious/issues/301)) ([35bc3c1](https://github.com/openfoodfacts/search-a-licious/commit/35bc3c17949f4023f15be86270011045c0f59b63))
* prepare crowdin usage to make the app translatable ([#244](https://github.com/openfoodfacts/search-a-licious/issues/244)) ([a321cd2](https://github.com/openfoodfacts/search-a-licious/commit/a321cd251cf07b27c33e496a2ead278f04180a69))


### Bug Fixes

* accept hyphen-words in requests ([#522](https://github.com/openfoodfacts/search-a-licious/issues/522)) ([06a283d](https://github.com/openfoodfacts/search-a-licious/commit/06a283d5ef91959d0a7d0c7bcfde08b7533614b8)), closes [#253](https://github.com/openfoodfacts/search-a-licious/issues/253)
* add repository condition ([#339](https://github.com/openfoodfacts/search-a-licious/issues/339)) ([9c4414a](https://github.com/openfoodfacts/search-a-licious/commit/9c4414a117dc718d03fc62f095afb1316ed4e3b5))
* always convert `images` field to legacy schema ([16598f3](https://github.com/openfoodfacts/search-a-licious/commit/16598f3c3b19aa70e28e28b3f9a405808884ec69))
* **api:** add CORS headers to unhandled error responses ([#523](https://github.com/openfoodfacts/search-a-licious/issues/523)) ([5bddcce](https://github.com/openfoodfacts/search-a-licious/commit/5bddcce9aaf77f2062ae2b7cd97f3f20b4b159f5))
* **api:** answer 422 instead of 500 for an empty /autocomplete query ([#548](https://github.com/openfoodfacts/search-a-licious/issues/548)) ([9fd519a](https://github.com/openfoodfacts/search-a-licious/commit/9fd519af7f256aa5c14e3792fd94c01afeb0c898)), closes [#547](https://github.com/openfoodfacts/search-a-licious/issues/547)
* **api:** answer 422 instead of 500 for an unknown index_id on /search ([#546](https://github.com/openfoodfacts/search-a-licious/issues/546)) ([847dcd4](https://github.com/openfoodfacts/search-a-licious/commit/847dcd413a172219b9bb14013abc4300b8c5e2f1))
* **api:** convert numeric bucket keys to strings in facets ([#489](https://github.com/openfoodfacts/search-a-licious/issues/489)) ([c3ebcf2](https://github.com/openfoodfacts/search-a-licious/commit/c3ebcf242cd3659820582ae4f8b32efba8171abc)), closes [#488](https://github.com/openfoodfacts/search-a-licious/issues/488)
* **api:** handle Elasticsearch errors on /document and /autocomplete ([#539](https://github.com/openfoodfacts/search-a-licious/issues/539)) ([0b656c2](https://github.com/openfoodfacts/search-a-licious/commit/0b656c2fdc1cc81cf3220d9fe2706374e02303fd))
* **api:** handle empty GET charts safely ([#422](https://github.com/openfoodfacts/search-a-licious/issues/422)) ([4e971fc](https://github.com/openfoodfacts/search-a-licious/commit/4e971fc1bc842841f11382e77ccbaf2a8d510255))
* **api:** Require page and page_size to be greater or equal to 1 ([#480](https://github.com/openfoodfacts/search-a-licious/issues/480)) ([dd06562](https://github.com/openfoodfacts/search-a-licious/commit/dd06562627e2fafcd44671dff934841e5c7d8cf5))
* **api:** restore the /off-test demo page ([#538](https://github.com/openfoodfacts/search-a-licious/issues/538)) ([56d5509](https://github.com/openfoodfacts/search-a-licious/commit/56d5509a1ae19b6d0c3b9c78256664bfe1450da7))
* **api:** return HTTP 400 for malformed numeric range queries and more ([#468](https://github.com/openfoodfacts/search-a-licious/issues/468)) ([f81bac7](https://github.com/openfoodfacts/search-a-licious/commit/f81bac7b1a7d8f3d992383d750c4efc0b70f5079))
* **api:** return proper search error status codes ([#376](https://github.com/openfoodfacts/search-a-licious/issues/376)) ([71f9f60](https://github.com/openfoodfacts/search-a-licious/commit/71f9f607f51015a6807edade484e362fcc5a3105))
* **api:** use structured placeholders in health logging ([#385](https://github.com/openfoodfacts/search-a-licious/issues/385)) ([0632107](https://github.com/openfoodfacts/search-a-licious/commit/0632107bf3075085c371dc05e95de1b39e863b8a))
* **autocomplete:** find brands in every language ([#586](https://github.com/openfoodfacts/search-a-licious/issues/586)) ([94ba193](https://github.com/openfoodfacts/search-a-licious/commit/94ba193297c08fcf649dd3a70d8b379daabd7f73))
* **autocomplete:** keep options of different taxonomies that share an id ([#575](https://github.com/openfoodfacts/search-a-licious/issues/575)) ([e6509b8](https://github.com/openfoodfacts/search-a-licious/commit/e6509b80e48824b2f5d40f571163ed9eb13c45d0))
* **autocomplete:** return at most size options ([#576](https://github.com/openfoodfacts/search-a-licious/issues/576)) ([4f64339](https://github.com/openfoodfacts/search-a-licious/commit/4f643399bdacd415b0159837e8e4c9ca2cd2011e))
* Changes for Green-Score ([#432](https://github.com/openfoodfacts/search-a-licious/issues/432)) ([7c02f67](https://github.com/openfoodfacts/search-a-licious/commit/7c02f67eb0d87d60f9f4739b99bfbf6ad97b2e6e))
* check document id after pre-processing ([#263](https://github.com/openfoodfacts/search-a-licious/issues/263)) ([d363b41](https://github.com/openfoodfacts/search-a-licious/commit/d363b41dc98452b788b84e672a021f63db41d5db))
* **ci:** correct USER_UID env var in pre-commit workflow ([#380](https://github.com/openfoodfacts/search-a-licious/issues/380)) ([e0838e4](https://github.com/openfoodfacts/search-a-licious/commit/e0838e4546fb2fd1af0933a547b3be5737167402))
* **ci:** prevent documentation builds from hanging ([#500](https://github.com/openfoodfacts/search-a-licious/issues/500)) ([7db9c85](https://github.com/openfoodfacts/search-a-licious/commit/7db9c85d60cdc00ddc80319052a85d57b6bf7ec4))
* **cli:** raise non-zero exit on import errors ([#378](https://github.com/openfoodfacts/search-a-licious/issues/378)) ([1fd2494](https://github.com/openfoodfacts/search-a-licious/commit/1fd2494f307e03a66294500a62a38fd4c31d4745))
* concurrency in secondary actions ([97b6a01](https://github.com/openfoodfacts/search-a-licious/commit/97b6a01e5c63cd90f0aeaeffa9a0ed420058915c))
* concurrency in secondary actions ([#507](https://github.com/openfoodfacts/search-a-licious/issues/507)) ([97b6a01](https://github.com/openfoodfacts/search-a-licious/commit/97b6a01e5c63cd90f0aeaeffa9a0ed420058915c))
* **config:** treat an empty CONFIG_PATH as not set ([#567](https://github.com/openfoodfacts/search-a-licious/issues/567)) ([ce8f836](https://github.com/openfoodfacts/search-a-licious/commit/ce8f836e98b78ab9e0c5e4f12f81ffaeb116d7c6))
* **config:** treat every numeric field type as numeric ([#540](https://github.com/openfoodfacts/search-a-licious/issues/540)) ([c54a7c8](https://github.com/openfoodfacts/search-a-licious/commit/c54a7c87e496b8aa52d72c20e36265702ef95ea8))
* **deps:** Bump vulnerable dependencies in frontend ([#353](https://github.com/openfoodfacts/search-a-licious/issues/353)) ([aa6d619](https://github.com/openfoodfacts/search-a-licious/commit/aa6d6193c81ea48c6a524cb52a88476dfff741e2))
* do not create docker volume on a specific place ([51a2450](https://github.com/openfoodfacts/search-a-licious/commit/51a2450ee84854686b593213bd74eae7794461a7))
* **docker:** Improve backend Docker build caching ([#424](https://github.com/openfoodfacts/search-a-licious/issues/424)) ([1c743c6](https://github.com/openfoodfacts/search-a-licious/commit/1c743c606133fc2f397f084928d1a27351b4e11d))
* fix brand taxonomy preprocessor after schema update ([#305](https://github.com/openfoodfacts/search-a-licious/issues/305)) ([81c78e0](https://github.com/openfoodfacts/search-a-licious/commit/81c78e0162c8d9d2035a2eb1f7d11ad70ff0a627)), closes [#304](https://github.com/openfoodfacts/search-a-licious/issues/304)
* fix broken pre-commit dependency ([0e7a8cf](https://github.com/openfoodfacts/search-a-licious/commit/0e7a8cf3a1537ee4decd8de2d008de6ff146d992))
* fix bug in convert_to_legacy_schema function ([#298](https://github.com/openfoodfacts/search-a-licious/issues/298)) ([8084a2b](https://github.com/openfoodfacts/search-a-licious/commit/8084a2b85e0967af1a5066af9c76aaa540a0b9d9))
* Fix check_translations pre-commit hook failures due to corrupted node_modules ([#326](https://github.com/openfoodfacts/search-a-licious/issues/326)) ([4c25f9a](https://github.com/openfoodfacts/search-a-licious/commit/4c25f9acf0021ecf9a28ca5f0572cd05ebfcca36))
* fix doc again ([e966ba5](https://github.com/openfoodfacts/search-a-licious/commit/e966ba5b7ad15eb9fa96a5d54da4b99088d3d9b4))
* fix doc again ([#508](https://github.com/openfoodfacts/search-a-licious/issues/508)) ([e966ba5](https://github.com/openfoodfacts/search-a-licious/commit/e966ba5b7ad15eb9fa96a5d54da4b99088d3d9b4))
* fix documentation building &gt;&gt; Debian 11 (Bullseye) to Bookworm ([#472](https://github.com/openfoodfacts/search-a-licious/issues/472)) ([108fe87](https://github.com/openfoodfacts/search-a-licious/commit/108fe87b39b3be5e478326f0a80170f2dcc0fda1))
* **frontend:** clear stale results and handle failed searches ([#487](https://github.com/openfoodfacts/search-a-licious/issues/487)) ([a7e7d1e](https://github.com/openfoodfacts/search-a-licious/commit/a7e7d1e9e0a0f546bda47d2c32053b347de16e16))
* handle invalid lucene query term values gracefully ([#268](https://github.com/openfoodfacts/search-a-licious/issues/268)) ([7644c29](https://github.com/openfoodfacts/search-a-licious/commit/7644c295a7cb737ddc6cc2ddce0f54191f3f402e)), closes [#253](https://github.com/openfoodfacts/search-a-licious/issues/253)
* **health:** do not replace the shared Elasticsearch client ([#504](https://github.com/openfoodfacts/search-a-licious/issues/504)) ([49addcd](https://github.com/openfoodfacts/search-a-licious/commit/49addcd26d235ae7db87d122f1cad888c83f1286))
* **health:** give up quickly when Redis does not answer ([#571](https://github.com/openfoodfacts/search-a-licious/issues/571)) ([98f5d92](https://github.com/openfoodfacts/search-a-licious/commit/98f5d92c53e6ff80d757df1b01d5f5c41339f75f))
* **import:** accept taxonomy entries with synonyms but no name ([#537](https://github.com/openfoodfacts/search-a-licious/issues/537)) ([3ccc950](https://github.com/openfoodfacts/search-a-licious/commit/3ccc9500eea4fab859acd1d996d93029aa11b4a4))
* **import:** add timeout and do not treat server errors as removed products ([#513](https://github.com/openfoodfacts/search-a-licious/issues/513)) ([9625b87](https://github.com/openfoodfacts/search-a-licious/commit/9625b8781e1a4816bfc63810fbcc1df935ea3af7))
* **import:** bound the errors written in the log and add a summary ([#580](https://github.com/openfoodfacts/search-a-licious/issues/580)) ([1fc24d4](https://github.com/openfoodfacts/search-a-licious/commit/1fc24d4e4d737221744d694528c77e2b93bffc34))
* **import:** delete removed products from the index ([#525](https://github.com/openfoodfacts/search-a-licious/issues/525)) ([3700648](https://github.com/openfoodfacts/search-a-licious/commit/370064838a6bd04cedf3b942877cc0bd0e628663))
* **import:** do not store failed taxonomy downloads, retry temporary errors ([#561](https://github.com/openfoodfacts/search-a-licious/issues/561)) ([b90fa36](https://github.com/openfoodfacts/search-a-licious/commit/b90fa36df5ec6c191a2678d7bc72f31721b1c329)), closes [#560](https://github.com/openfoodfacts/search-a-licious/issues/560)
* **import:** fail clearly when catching up on an empty index ([#535](https://github.com/openfoodfacts/search-a-licious/issues/535)) ([3e4b3ca](https://github.com/openfoodfacts/search-a-licious/commit/3e4b3cad4cf66d7256665acb392775665adcb841))
* **import:** log taxonomy bulk errors when only some documents fail ([#554](https://github.com/openfoodfacts/search-a-licious/issues/554)) ([9601159](https://github.com/openfoodfacts/search-a-licious/commit/9601159d45293e65ce68c1b963be90f81eaa9a97))
* **import:** reload search analyzers on the real index name ([#536](https://github.com/openfoodfacts/search-a-licious/issues/536)) ([0686f09](https://github.com/openfoodfacts/search-a-licious/commit/0686f09316933c4238605216a429f5fb26e16d5e))
* **import:** report documents that fail to be prepared during import ([#557](https://github.com/openfoodfacts/search-a-licious/issues/557)) ([9b3e2ba](https://github.com/openfoodfacts/search-a-licious/commit/9b3e2baad36a526eccc6f9541a48e602d34de237)), closes [#556](https://github.com/openfoodfacts/search-a-licious/issues/556)
* **indexing:** convert dates written YYYY/MM/DD to ISO format ([#559](https://github.com/openfoodfacts/search-a-licious/issues/559)) ([912bb90](https://github.com/openfoodfacts/search-a-licious/commit/912bb909a73afa2e35ae7d1f3ffc80e8dd570876))
* **indexing:** use the Czech analyzer for cs fields ([#490](https://github.com/openfoodfacts/search-a-licious/issues/490)) ([49e3492](https://github.com/openfoodfacts/search-a-licious/commit/49e34929e69a0cc89b81b96a4f618fe42bf66c2d))
* make import more robust ([#441](https://github.com/openfoodfacts/search-a-licious/issues/441)) ([328f28e](https://github.com/openfoodfacts/search-a-licious/commit/328f28e3c613a86b69b572b8c5c7bfb930857abb))
* on getting _id in indexing ([#266](https://github.com/openfoodfacts/search-a-licious/issues/266)) ([f792240](https://github.com/openfoodfacts/search-a-licious/commit/f79224052bcfb98dbeb2182f90609c242eedca7b))
* Potential fix for 1 code quality finding ([#370](https://github.com/openfoodfacts/search-a-licious/issues/370)) ([a8f167b](https://github.com/openfoodfacts/search-a-licious/commit/a8f167b5e66656998e2c18c04406f85615889369))
* **query:** accept hyphens in field names ([#511](https://github.com/openfoodfacts/search-a-licious/issues/511)) ([55cd6d6](https://github.com/openfoodfacts/search-a-licious/commit/55cd6d6a50b94546846b57e166cdcadfa12a3096))
* **query:** accept negative bounds in range queries ([#550](https://github.com/openfoodfacts/search-a-licious/issues/550)) ([dbd602f](https://github.com/openfoodfacts/search-a-licious/commit/dbd602f293b6003293861fe4951d0902fccb6bd5))
* **query:** do not crash on queries made only of a negation ([#515](https://github.com/openfoodfacts/search-a-licious/issues/515)) ([9af73c4](https://github.com/openfoodfacts/search-a-licious/commit/9af73c43267f17c8d48a1d43a038ec595df585d0))
* **query:** support fuzzy words and refuse free ranges in full text queries ([#528](https://github.com/openfoodfacts/search-a-licious/issues/528)) ([0a86435](https://github.com/openfoodfacts/search-a-licious/commit/0a8643576e98816afc3d4372fb379dc2ad1b4918))
* **query:** use luqum thread safe parser ([#502](https://github.com/openfoodfacts/search-a-licious/issues/502)) ([332d52c](https://github.com/openfoodfacts/search-a-licious/commit/332d52c30a3c3a9c4c8d45f231bcaa5997500728))
* **query:** validate nested sub-fields in Lucene query checker (#SAL-TECHDEBT-010) ([#470](https://github.com/openfoodfacts/search-a-licious/issues/470)) ([65b4b4e](https://github.com/openfoodfacts/search-a-licious/commit/65b4b4ef4bf97d9a71b548a6da52924a121a3b84))
* **search:** answer 400 when the query is nested too deeply ([#583](https://github.com/openfoodfacts/search-a-licious/issues/583)) ([f28168d](https://github.com/openfoodfacts/search-a-licious/commit/f28168de86b9e4c7207d008817a8c0523c7c7424))
* **search:** answer 503 when a search times out ([#552](https://github.com/openfoodfacts/search-a-licious/issues/552)) ([6704cf8](https://github.com/openfoodfacts/search-a-licious/commit/6704cf8cce478cc800cbdf5ef96fe3123032b875))
* **search:** invalidate runtime caches when config changes ([#387](https://github.com/openfoodfacts/search-a-licious/issues/387)) ([39d0f36](https://github.com/openfoodfacts/search-a-licious/commit/39d0f36c1664838cc2ce2ab39356ded49bb8c536))
* **search:** keep facet ids when the taxonomy names cannot be fetched ([#563](https://github.com/openfoodfacts/search-a-licious/issues/563)) ([8d0f896](https://github.com/openfoodfacts/search-a-licious/commit/8d0f89609e4ce266dd97fffc1778ce438c1dacb4))
* **search:** remove default_field from wildcard full text queries ([#506](https://github.com/openfoodfacts/search-a-licious/issues/506)) ([83ebf49](https://github.com/openfoodfacts/search-a-licious/commit/83ebf499cfca215f54d354af417bf1bc928d9b81))
* **search:** skip selected images without a language ([#482](https://github.com/openfoodfacts/search-a-licious/issues/482)) ([f422dab](https://github.com/openfoodfacts/search-a-licious/commit/f422dab91981610eecd440d0795b4018b18a3744))
* setup CORS as a public API ([d921923](https://github.com/openfoodfacts/search-a-licious/commit/d92192344e3e868b7bc4a3ec086ac0850686db82))
* **tests:** Add --wait option to API integration tests for Elasticsearch startup ([#383](https://github.com/openfoodfacts/search-a-licious/issues/383)) ([495b487](https://github.com/openfoodfacts/search-a-licious/commit/495b4879c9d9570854a693d4f95537f44f30cf1c))
* top bar search resets state instead of refining ([#417](https://github.com/openfoodfacts/search-a-licious/issues/417)) ([dae7b4a](https://github.com/openfoodfacts/search-a-licious/commit/dae7b4a79b0010c74653099ac376cd58cd410b11))
* type hints after pre-commit update ([#269](https://github.com/openfoodfacts/search-a-licious/issues/269)) ([acd55a1](https://github.com/openfoodfacts/search-a-licious/commit/acd55a178c26f16d7904d4b2e03a0b7dfc5b4405))

## [1.4.0](https://github.com/openfoodfacts/search-a-licious/compare/v1.3.0...v1.4.0) (2024-07-25)


### Features

* add default images for products without image in off.html [#208](https://github.com/openfoodfacts/search-a-licious/issues/208) ([#220](https://github.com/openfoodfacts/search-a-licious/issues/220)) ([e4456f3](https://github.com/openfoodfacts/search-a-licious/commit/e4456f3f42caa130a007e4b502cea83a64b7a43d))
* add loader in search-results ([#209](https://github.com/openfoodfacts/search-a-licious/issues/209)) ([0ee92b5](https://github.com/openfoodfacts/search-a-licious/commit/0ee92b5d3f73b7982d6c38a9e5aabbe11e4c5809))
* be able to create scatter plots ([#189](https://github.com/openfoodfacts/search-a-licious/issues/189)) ([92e1c1b](https://github.com/openfoodfacts/search-a-licious/commit/92e1c1bd78ff457fd4b6ce5c52e9a3f7fbb9be65))
* hide chart when search is not launched ([#214](https://github.com/openfoodfacts/search-a-licious/issues/214)) ([468a4c6](https://github.com/openfoodfacts/search-a-licious/commit/468a4c662ae9d702fe90cadc339f91a09353b7ad))
* update count and refacto code with Signal ([#203](https://github.com/openfoodfacts/search-a-licious/issues/203)) ([9fbec21](https://github.com/openfoodfacts/search-a-licious/commit/9fbec21b81a0c92185b29582556edfcb8461d897))


### Bug Fixes

* move docs and fix content ([#215](https://github.com/openfoodfacts/search-a-licious/issues/215)) ([2bc06c3](https://github.com/openfoodfacts/search-a-licious/commit/2bc06c3f46b50d4458763327ccd53a4c7d3ad1a8))

## [1.3.0](https://github.com/openfoodfacts/search-a-licious/compare/v1.2.0...v1.3.0) (2024-06-28)


### Features

* add autocomplete in search bar ([#165](https://github.com/openfoodfacts/search-a-licious/issues/165)) ([263834a](https://github.com/openfoodfacts/search-a-licious/commit/263834ab681cad5e5cb064ab2f69ffdaa93a71e7))
* add checkbox, radio, toggle components ([#175](https://github.com/openfoodfacts/search-a-licious/issues/175)) ([608e68a](https://github.com/openfoodfacts/search-a-licious/commit/608e68aa75176c1d57a9a133183f223618827aa2))
* Add i18n ([#171](https://github.com/openfoodfacts/search-a-licious/issues/171)) ([ffed458](https://github.com/openfoodfacts/search-a-licious/commit/ffed4589f4bbaf3134a2dbd71d55a7071894a2c5))
* add search params in url ([#142](https://github.com/openfoodfacts/search-a-licious/issues/142)) ([17fabbb](https://github.com/openfoodfacts/search-a-licious/commit/17fabbbfc67166b74692a2c775e15d8f24d31714))
* Change CORS headers to allow JS queries ([#131](https://github.com/openfoodfacts/search-a-licious/issues/131)) ([5d1da6e](https://github.com/openfoodfacts/search-a-licious/commit/5d1da6e46566c17adc1d654fb2bfc8617d04e993))
* Count result ([#151](https://github.com/openfoodfacts/search-a-licious/issues/151)) ([cc4e4b6](https://github.com/openfoodfacts/search-a-licious/commit/cc4e4b6057e0499c304207730b30ddec27d5334d))
* create healthchecks api  ([#133](https://github.com/openfoodfacts/search-a-licious/issues/133)) ([b351338](https://github.com/openfoodfacts/search-a-licious/commit/b351338f37feeb7c37ca7f145ccc7b3d2a40b3a5))
* handle multiple concurrent request ([#164](https://github.com/openfoodfacts/search-a-licious/issues/164)) ([2c34b06](https://github.com/openfoodfacts/search-a-licious/commit/2c34b06dcfd5df64fa235675e3c6dca1b0a751a3))
* implement scores distributions charts using vega  ([837a658](https://github.com/openfoodfacts/search-a-licious/commit/837a6588212238456b3418d4e816f69c1218f03f)), closes [#157](https://github.com/openfoodfacts/search-a-licious/issues/157)
* implement vega charts serverside ([8be0a9f](https://github.com/openfoodfacts/search-a-licious/commit/8be0a9f148f72d24a12ff93d72162ef07cac7b06)), closes [#185](https://github.com/openfoodfacts/search-a-licious/issues/185)
* move buttons outside the search-bar ([#197](https://github.com/openfoodfacts/search-a-licious/issues/197)) ([3c9052c](https://github.com/openfoodfacts/search-a-licious/commit/3c9052c42216c2ecf4be6f217d39ff57d0930b7e))
* personal sort with demo ([#174](https://github.com/openfoodfacts/search-a-licious/issues/174)) ([4484d51](https://github.com/openfoodfacts/search-a-licious/commit/4484d51bc520e57d42265a95ef9db19356161353))
* return selected facets in search API ([#118](https://github.com/openfoodfacts/search-a-licious/issues/118)) ([9c3cdb2](https://github.com/openfoodfacts/search-a-licious/commit/9c3cdb2d4080a767a97efcc229da460924e28b0c)), closes [#115](https://github.com/openfoodfacts/search-a-licious/issues/115)
* Search facets ([#103](https://github.com/openfoodfacts/search-a-licious/issues/103)) ([4bbada5](https://github.com/openfoodfacts/search-a-licious/commit/4bbada56c8f3df7c6752e120d5d4b8ccea702ecf))
* showcase new demo on home ([#201](https://github.com/openfoodfacts/search-a-licious/issues/201)) ([1cb9cdd](https://github.com/openfoodfacts/search-a-licious/commit/1cb9cdd6e78ffb5a03c380a4df34da5110a82d29))
* sorting component ([#166](https://github.com/openfoodfacts/search-a-licious/issues/166)) ([3717e3a](https://github.com/openfoodfacts/search-a-licious/commit/3717e3a52beb5f74ca8eebb6a31dadadb3cd58be))
* sorting with scripts API ([#137](https://github.com/openfoodfacts/search-a-licious/issues/137)) ([6276477](https://github.com/openfoodfacts/search-a-licious/commit/6276477b64ff3276d10a0e1816ee82c8fdb69c09))
* translating facets values using taxonomies ([#121](https://github.com/openfoodfacts/search-a-licious/issues/121)) ([d1162e0](https://github.com/openfoodfacts/search-a-licious/commit/d1162e0ebd5668f55d5e1263ee2187efbed1cd31)), closes [#120](https://github.com/openfoodfacts/search-a-licious/issues/120)
* update search bar to add "Search" text ([#188](https://github.com/openfoodfacts/search-a-licious/issues/188)) ([93d1ff2](https://github.com/openfoodfacts/search-a-licious/commit/93d1ff21ca867b1de151229271af990252e8e2e4))
* update search-bar ([#194](https://github.com/openfoodfacts/search-a-licious/issues/194)) ([72ae1fd](https://github.com/openfoodfacts/search-a-licious/commit/72ae1fd5f6fcff820fb06973a80caae731be035b))
* user can select a facet value eg category which is not yet displayed - fixes [#125](https://github.com/openfoodfacts/search-a-licious/issues/125) ([#134](https://github.com/openfoodfacts/search-a-licious/issues/134)) ([10bc65d](https://github.com/openfoodfacts/search-a-licious/commit/10bc65d310c6c90dd63da62e00c9159ca2797497))


### Bug Fixes

* add ensure_network to make up command ([#149](https://github.com/openfoodfacts/search-a-licious/issues/149)) ([f6c587a](https://github.com/openfoodfacts/search-a-licious/commit/f6c587af5757744ef65b5eeac6591cb172ec9299))
* add some frontend fixes ([#183](https://github.com/openfoodfacts/search-a-licious/issues/183)) ([7479c9e](https://github.com/openfoodfacts/search-a-licious/commit/7479c9e14f1b955e25a5b4876d7361dcbdfd0f8d))
* catch more luqum exceptions when parsing queries ([616c657](https://github.com/openfoodfacts/search-a-licious/commit/616c6579dc5ce597cdedb6f66d05c93c1cb2880b))
* default preferences to avoid failure on first use ([#187](https://github.com/openfoodfacts/search-a-licious/issues/187)) ([843c503](https://github.com/openfoodfacts/search-a-licious/commit/843c503dc08cc6ae8fb68bc80d4d16dfc31af02f))
* fix logo markdown in README.md ([d5c660b](https://github.com/openfoodfacts/search-a-licious/commit/d5c660be1bdbbdcbbdcc95e16a8d53524b12782a))
* fix typing in app.query module ([2ef3c7e](https://github.com/openfoodfacts/search-a-licious/commit/2ef3c7efd54e893d535449c4d9d0cd6fd56748e5))
* i18n are not loaded because is dynamically import ([#199](https://github.com/openfoodfacts/search-a-licious/issues/199)) ([0bcac0e](https://github.com/openfoodfacts/search-a-licious/commit/0bcac0ed427cec2a10b53b2007cacada73268875))
* improve "npx playwright install-deps" in frontend/dockerfile ([#130](https://github.com/openfoodfacts/search-a-licious/issues/130)) ([b50e422](https://github.com/openfoodfacts/search-a-licious/commit/b50e4222005dc555be6be694b01402602c3e6b42))
* lint ([#196](https://github.com/openfoodfacts/search-a-licious/issues/196)) ([bb5541b](https://github.com/openfoodfacts/search-a-licious/commit/bb5541bee6140c320739e7afdc117d8759d2fab5))
* translations ([#195](https://github.com/openfoodfacts/search-a-licious/issues/195)) ([8b84289](https://github.com/openfoodfacts/search-a-licious/commit/8b842897958595820cb49491c8ac521e2cb92c52))

## [1.2.0](https://github.com/openfoodfacts/search-a-licious/compare/v1.1.2...v1.2.0) (2024-04-29)


### Features

* pagination component ([#101](https://github.com/openfoodfacts/search-a-licious/issues/101)) ([3b254eb](https://github.com/openfoodfacts/search-a-licious/commit/3b254eb4a5e08608bc2dd700304d8cd136e59727))
* search bar component ([#95](https://github.com/openfoodfacts/search-a-licious/issues/95)) ([6eaa132](https://github.com/openfoodfacts/search-a-licious/commit/6eaa1328dc7b9e51d6908b096a33a4f6777110d4))
* Search results component ([#98](https://github.com/openfoodfacts/search-a-licious/issues/98)) ([ae949ea](https://github.com/openfoodfacts/search-a-licious/commit/ae949ea79441188febf9ef800941e89e7a7f6ea9))
* some CSS ([#102](https://github.com/openfoodfacts/search-a-licious/issues/102)) ([2b3ae2d](https://github.com/openfoodfacts/search-a-licious/commit/2b3ae2d3d5c30198ca467923880dfb4fc46b017b))


### Bug Fixes

* don't display debug information by default ([56ee123](https://github.com/openfoodfacts/search-a-licious/commit/56ee123ac51ad2742a6644236ccf4ef6129702c0))
* fix front-end docker configuration ([6d8e8fc](https://github.com/openfoodfacts/search-a-licious/commit/6d8e8fc7aaf5e8c8b4586ac5f6d08382e7b5ff9c))
* improve display of score when score is missing ([04ceff4](https://github.com/openfoodfacts/search-a-licious/commit/04ceff4f0e9fd2736fc689b310b34cb2a36350d7))

## [1.1.2](https://github.com/openfoodfacts/search-a-licious/compare/v1.1.1...v1.1.2) (2024-02-23)


### Technical

* add redis host for production ([705f5c2](https://github.com/openfoodfacts/search-a-licious/commit/705f5c2fdb94e6aefc6449815c2fd4da018b2e36))
* remove rediscache volume ([5e4b152](https://github.com/openfoodfacts/search-a-licious/commit/5e4b1525a7fd0fc6ec2c898d16d94a881922eaa8))
* set OFF_API_URL envvar in deployment config ([1ba1729](https://github.com/openfoodfacts/search-a-licious/commit/1ba1729a8b6287c2edb95770dcacd9f8a8bf4693))

## [1.1.1](https://github.com/openfoodfacts/search-a-licious/compare/v1.1.0...v1.1.1) (2024-02-01)


### Technical

* fix release-please configuration for prod env ([65018f3](https://github.com/openfoodfacts/search-a-licious/commit/65018f3bb3b7efb19526ea14899f3e7774be626a))

## [1.1.0](https://github.com/openfoodfacts/search-a-licious/compare/v1.0.0...v1.1.0) (2024-01-31)


### Features

* add support for multiple indices ([4edabfe](https://github.com/openfoodfacts/search-a-licious/commit/4edabfe6af697eb7427a1d23be4c81124095981f))
* use Redis Stream support ([fcf0f21](https://github.com/openfoodfacts/search-a-licious/commit/fcf0f211ad7de2f9edfd3c3b14558f54f8436b73))


### Bug Fixes

* add debug logs ([05bc61d](https://github.com/openfoodfacts/search-a-licious/commit/05bc61d1189d57e46d52bbeff2a5b781c5b6b9b3))
* catch NotFound index error from Elasticsearch ([a8eecb7](https://github.com/openfoodfacts/search-a-licious/commit/a8eecb7014cf2d00143e304eab6b78fcbb79cf83))
* fix a few mypy errors ([96445e5](https://github.com/openfoodfacts/search-a-licious/commit/96445e5b5c665929d9e2268afefbcbd575039e48))
* fix all mypy issues and enable mypy in pre-commit hooks ([052d670](https://github.com/openfoodfacts/search-a-licious/commit/052d6705a1c4f76591fee7f214456cd292a1a825))
* fix icon URLs ([654ef91](https://github.com/openfoodfacts/search-a-licious/commit/654ef91d8dd289eb9dca2966dd018f80af758ae4))
* fix production redis host ([14d4fce](https://github.com/openfoodfacts/search-a-licious/commit/14d4fced815490789bd1ac522ee812645bb4fc3b))
* ping redis in run_update_daemon at startup ([b379021](https://github.com/openfoodfacts/search-a-licious/commit/b379021092f14a0064b839522f2ec88e8f913869))
* popularity_key must be a long fieldtype ([f35a902](https://github.com/openfoodfacts/search-a-licious/commit/f35a90291409ff8021c70682261c61c3539259f6))
* set python version in pre-commit github action config ([59376b1](https://github.com/openfoodfacts/search-a-licious/commit/59376b1226df2fc739a011a6a73d4d5be210a576))
* support more fields and add a more flexible way to handle fields ([79fbb0a](https://github.com/openfoodfacts/search-a-licious/commit/79fbb0a8ead3ba85b46942a5b9b27baad4c21ed3))
* support null `q` in build_search_query ([5ee0fdd](https://github.com/openfoodfacts/search-a-licious/commit/5ee0fdd47959cd254176205b3865197724743f95))

## 1.0.0 (2023-11-29)


### Features

* add aggregation info to web interface ([c9fd119](https://github.com/openfoodfacts/search-a-licious/commit/c9fd119b29e2a4f1ae4ba30b26d877a705745f80))
* add basic facet view (term bucket with # of items for each value) ([930b335](https://github.com/openfoodfacts/search-a-licious/commit/930b335ff68d9fd735904bc863e67a97c2aac323))
* add basic search page for demo ([10a65c1](https://github.com/openfoodfacts/search-a-licious/commit/10a65c143966cb98872512987306198e54a5fd75))
* add disabled field type ([396750b](https://github.com/openfoodfacts/search-a-licious/commit/396750bd09ab50c203db8948c3b7ee0e6380d382))
* add fully indexed nutriments field ([946e4e1](https://github.com/openfoodfacts/search-a-licious/commit/946e4e1efa22ede00e481df915f1c65857cf1325))
* add logo ([#34](https://github.com/openfoodfacts/search-a-licious/issues/34)) ([d80ce78](https://github.com/openfoodfacts/search-a-licious/commit/d80ce783d44fbd1eefd647453fc8fa1e07b142a7))
* add obsolete field ([4c82f3d](https://github.com/openfoodfacts/search-a-licious/commit/4c82f3d1e57a90c937d04e5e4af5c67c34c72985))
* add possibility to set logging level in config ([3540190](https://github.com/openfoodfacts/search-a-licious/commit/354019086be03cbe96f37dbebc09db40139bfe22))
* add real pagination to search API ([0b120a1](https://github.com/openfoodfacts/search-a-licious/commit/0b120a13305491d9fb6b0c7c28d4857844a31fb8))
* add robots.txt ([d4a89be](https://github.com/openfoodfacts/search-a-licious/commit/d4a89be30318b9e265cf8e319be9a574f8f2b13d))
* add sentry for bug tracking ([9529b52](https://github.com/openfoodfacts/search-a-licious/commit/9529b52a0fb9ffdcccfaa192d4f91ccd885ad5c0))
* add sorting capabilities ([bffa6e6](https://github.com/openfoodfacts/search-a-licious/commit/bffa6e69b6497e3dfb8d761ef22bfbeb88d97e3c))
* add support for synonyms for taxonomy field types ([3060c7f](https://github.com/openfoodfacts/search-a-licious/commit/3060c7f4278c9f9a3b13c8f5872753b8d3987323))
* add total number of results ([b0c8c0d](https://github.com/openfoodfacts/search-a-licious/commit/b0c8c0dd17d0f9b934eec473b851d09494e92183))
* allow to pass config param in import-data command ([fadac9a](https://github.com/openfoodfacts/search-a-licious/commit/fadac9a5177c3d1dfeeb19fbdc20bdb1e3e89423))
* first use of luqum for filtering ([a78f8eb](https://github.com/openfoodfacts/search-a-licious/commit/a78f8ebfa26e224946721b32b7e1ba3a6a198c6c))
* improve automatization of field def & add lang analyzers ([2eff548](https://github.com/openfoodfacts/search-a-licious/commit/2eff5487b50bac9d73643290c194e7c21afb0626))
* improve Makefile ([2f7fa16](https://github.com/openfoodfacts/search-a-licious/commit/2f7fa169cb9c56114c5aa331551d498ae3f3bb4c))
* make queue manager a standalone process ([#23](https://github.com/openfoodfacts/search-a-licious/issues/23)) ([3a588ab](https://github.com/openfoodfacts/search-a-licious/commit/3a588ab7650e36f21407fbbc99a8ffc1c860d5dc))
* move default taxonomy cache dir to /opt/search/data/taxonomies ([ab733fb](https://github.com/openfoodfacts/search-a-licious/commit/ab733fb4821faa9303651b98f71918cc121d12a5))
* Set network dynamically + docker improvements ([#9](https://github.com/openfoodfacts/search-a-licious/issues/9)) ([7b9df96](https://github.com/openfoodfacts/search-a-licious/commit/7b9df9665818fdf3ed2efd8d5b09514398990522))
* Simplify docker, removing certs ([#18](https://github.com/openfoodfacts/search-a-licious/issues/18)) ([8809f0e](https://github.com/openfoodfacts/search-a-licious/commit/8809f0e8327831e47e63666d58c90b5f1fe2b604))
* switch to Poetry ([e370d1f](https://github.com/openfoodfacts/search-a-licious/commit/e370d1fce83c0c3d65878646cf1d1f03f4d2302a))
* use pydantic-settings for settings management ([82c2f99](https://github.com/openfoodfacts/search-a-licious/commit/82c2f990f7b13505b909f73ea8cb2fc00d3d655b))
* use yaml configuration file ([7cb6274](https://github.com/openfoodfacts/search-a-licious/commit/7cb627406ce4b3792fe3e877d61b2c388db9cb74))


### Bug Fixes

* add error if Elasticsearch max number of results is reached ([4f7c564](https://github.com/openfoodfacts/search-a-licious/commit/4f7c5640774e704d3e37ddc9be725ae08c919e4c))
* add more fields to Open Food Facts config ([8bef861](https://github.com/openfoodfacts/search-a-licious/commit/8bef86135908f5557f21232581a3cd716ab2a7ce))
* add some types ([4e3726f](https://github.com/openfoodfacts/search-a-licious/commit/4e3726fc8da7496fde9a76bd9e9230a08c548cf1))
* all containers needs to be in default network ([9cd7741](https://github.com/openfoodfacts/search-a-licious/commit/9cd7741c3125f62f8a53e12834f5c374d893eb39))
* also add "names" field from taxonomy during indexation ([eea5726](https://github.com/openfoodfacts/search-a-licious/commit/eea5726e9f62a1baa85dec9d781f0e3f20c7d8f5))
* bug fix in indexing.py ([1d14d02](https://github.com/openfoodfacts/search-a-licious/commit/1d14d02ff2eaa0ab83178423d79b96f88177b09b))
* bug fixes in product.py ([0d6aec2](https://github.com/openfoodfacts/search-a-licious/commit/0d6aec2b3498a00a305c8fcc996beaf034f05bf3))
* delete legacy log messages ([bb45521](https://github.com/openfoodfacts/search-a-licious/commit/bb45521ea42b7cf438457663f5d6865faafbbf3d))
* delete multi config param ([48b24b9](https://github.com/openfoodfacts/search-a-licious/commit/48b24b908a3e139f37ea6eb598eab79fa848049d))
* don't index all language subfields ([2655751](https://github.com/openfoodfacts/search-a-licious/commit/26557515939484ca94e5253e56139784e2642c84))
* fix bug in elasticvue entrypoint ([bff5a84](https://github.com/openfoodfacts/search-a-licious/commit/bff5a8416168eb185b01797a8f6e48f2b6154cc9))
* fix bug in parse_lucene_dsl_query ([e4005cc](https://github.com/openfoodfacts/search-a-licious/commit/e4005cce0d551b642aeaa0df0866480a44c51dea))
* fix bug in parse_lucene_query ([ea25d36](https://github.com/openfoodfacts/search-a-licious/commit/ea25d36bf3d4a1075ad1398e92ffac9ca564c0d1))
* fix bug in postprocessing ([4df7893](https://github.com/openfoodfacts/search-a-licious/commit/4df7893716621143b143c71b3febe74e7aa49b4f))
* fix bug in queue.py ([a2f231a](https://github.com/openfoodfacts/search-a-licious/commit/a2f231a22e0f77f94fa6b6878288ace2a4d5d243))
* fix bugs in filter queries ([732a08a](https://github.com/openfoodfacts/search-a-licious/commit/732a08ae791f3783b5cb44bfb773a8920488a53d))
* fix CLI with config param ([950d28b](https://github.com/openfoodfacts/search-a-licious/commit/950d28b732a2c83680b96a034803cb02c3b056f7))
* fix common net for staging ([#27](https://github.com/openfoodfacts/search-a-licious/issues/27)) ([9847ec2](https://github.com/openfoodfacts/search-a-licious/commit/9847ec2de0a18e1e5be4651db66dfd4fb880867c))
* fix Dockerfile ([a7bca25](https://github.com/openfoodfacts/search-a-licious/commit/a7bca258687f5bf6642abba299dafd67774adc59))
* fix error while saving coverage ([911d1a2](https://github.com/openfoodfacts/search-a-licious/commit/911d1a28315e0177d3745a93093304d2fb206826))
* fix fields parameter in /search ([8cc282b](https://github.com/openfoodfacts/search-a-licious/commit/8cc282bc68cfaaf67c3b131c4390211b32c799c2))
* fix flake8 errors ([8138312](https://github.com/openfoodfacts/search-a-licious/commit/81383121997da4a1e5c684f9f14655cbff24006e))
* fix flake8 issues ([3d45507](https://github.com/openfoodfacts/search-a-licious/commit/3d455070ea4e030896a1a6f5c58de655f5bddd96))
* fix get_redis_updates function ([c93fc6c](https://github.com/openfoodfacts/search-a-licious/commit/c93fc6c7a6f84700aa228085626e5b0b6fc16d1b))
* fix isort issues ([fdc8d7f](https://github.com/openfoodfacts/search-a-licious/commit/fdc8d7f3a9c6ed2ce8958f19d3447f1c32ec6812))
* fix langs field in /search ([9a61270](https://github.com/openfoodfacts/search-a-licious/commit/9a612702ad2d1a8b3ba0413a26c350a66bf51933))
* fix linting ([bd2c82a](https://github.com/openfoodfacts/search-a-licious/commit/bd2c82a0cde8f205501fef3a1d06b76a32e0853f))
* fix mypy warnings ([7735dac](https://github.com/openfoodfacts/search-a-licious/commit/7735daceda46ea50bc0433064f6d687e0439007f))
* fix pep8 warning ([a74480c](https://github.com/openfoodfacts/search-a-licious/commit/a74480c0edeb2a4105086c2436ba40bedf017d1a))
* fix redis queue manager ([8addc8c](https://github.com/openfoodfacts/search-a-licious/commit/8addc8c8d389ca3e7313023baf4d6fe1a8632d3c))
* fix sort by in search results page ([4a697b3](https://github.com/openfoodfacts/search-a-licious/commit/4a697b35d470ac1a0d043881bf45fbd69e6da894))
* fix sort in display results ([dfa952a](https://github.com/openfoodfacts/search-a-licious/commit/dfa952aec056021c1ce7ffdf408ceb6017042fb1))
* fix sorting ([313ea26](https://github.com/openfoodfacts/search-a-licious/commit/313ea261f7d07ea68ac3c753fa6930d139b28c6c))
* fix type error in from_dict ([05f399e](https://github.com/openfoodfacts/search-a-licious/commit/05f399e6345d896d60b00accae03be2571bcc266))
* fix unit tests ([ba2e8f1](https://github.com/openfoodfacts/search-a-licious/commit/ba2e8f1fb07dfe87ff459f59bb1509b104ec6f34))
* improve autocomplete ([eca6445](https://github.com/openfoodfacts/search-a-licious/commit/eca64451a7d0b0ab6c289c7faa795f47354d81d1))
* improve error handling in API ([00ca62d](https://github.com/openfoodfacts/search-a-licious/commit/00ca62daca8501a5a2a36f92d2609e4831b34683))
* improve field configuration ([1195ba1](https://github.com/openfoodfacts/search-a-licious/commit/1195ba16238022c9bcfe04f1f04aa221b37fba93))
* improve search results ([b4a3491](https://github.com/openfoodfacts/search-a-licious/commit/b4a349192d9a4951cca6bc1d85d56c9ebcd7a79c))
* improve templates ([8b6bde7](https://github.com/openfoodfacts/search-a-licious/commit/8b6bde7edccbe0763d9c6ff8a12fb007354dcda8))
* index main subfield for text_lang ([94a764f](https://github.com/openfoodfacts/search-a-licious/commit/94a764fedb5736da3a65664d0accc8aa0ac6134b))
* logo in readme ([#35](https://github.com/openfoodfacts/search-a-licious/issues/35)) ([cdd56b3](https://github.com/openfoodfacts/search-a-licious/commit/cdd56b3816a86f131293bcaed64757e5c334ee6b))
* make clearer distinction between supported_langs types ([f3e26de](https://github.com/openfoodfacts/search-a-licious/commit/f3e26deea2e247b318025e4113779a07d675845b))
* make CLI work outside docker ([42cb9e2](https://github.com/openfoodfacts/search-a-licious/commit/42cb9e20fdf0a77491921b6a7971f0b1d8f6b5ca))
* off url from env ([#22](https://github.com/openfoodfacts/search-a-licious/issues/22)) ([eeba4c4](https://github.com/openfoodfacts/search-a-licious/commit/eeba4c418ad335fa73ff9fadc659e4157a20ba3f))
* only select a subset of nutriment fields (openfoodfacts) ([ead132c](https://github.com/openfoodfacts/search-a-licious/commit/ead132c21882845da9be1d05f93800e47c214e98))
* remove duplicated function ([25499de](https://github.com/openfoodfacts/search-a-licious/commit/25499ded817f1fc26479683fdc4c843986712a2d))
* remove duplicated taxonomy ([48a1fb4](https://github.com/openfoodfacts/search-a-licious/commit/48a1fb41a80f7ba9f124e30af0da8b156b3b5123))
* remove requirements.txt ([71a75a6](https://github.com/openfoodfacts/search-a-licious/commit/71a75a6decb54865c82c9af2303ae7485b751d8f))
* remove unwanted use of global variable CONFIG ([2d814ea](https://github.com/openfoodfacts/search-a-licious/commit/2d814eae3bfab7efde44788fcb2721d493a03d62))
* rename include_multi_match into full_text_search ([7ef5ac3](https://github.com/openfoodfacts/search-a-licious/commit/7ef5ac30584cabe3ad9995006732c547880dae4c))
* set "black" as isort profile ([356a1eb](https://github.com/openfoodfacts/search-a-licious/commit/356a1ebdee716ef55a5af511eb62b9ae3db003a8))
* switch image name back to original value ([ae950ed](https://github.com/openfoodfacts/search-a-licious/commit/ae950ed544070e8b33e9ac17da145c159ec2c76d))
* temporarily disable pre-commit config ([b4d7658](https://github.com/openfoodfacts/search-a-licious/commit/b4d7658a86bd48874ba438de8239c507cbc741da))
* update after autocomplete PR ([1d4a9e8](https://github.com/openfoodfacts/search-a-licious/commit/1d4a9e8527c6b902eca04e610728d42f87b044a8))
* update JSON schema ([a5f33a4](https://github.com/openfoodfacts/search-a-licious/commit/a5f33a4bf586c3db7613837aa7259f89ea8e6b2b))
* update pre-commit hook ([9fe4266](https://github.com/openfoodfacts/search-a-licious/commit/9fe4266c979337063b1724a70bbeb07b3516664a))
* use custom autocomplete analyzers for a few langs ([05ef77a](https://github.com/openfoodfacts/search-a-licious/commit/05ef77ab6635edad7f17eb1e45eddaf89217ccf1))
* use JSONL as input format ([c24d2f5](https://github.com/openfoodfacts/search-a-licious/commit/c24d2f5883a978fca2c9b8aa3a55a9c065b46adb))
* use lang instead of lc in add_images_urls_to_product ([e43e1a2](https://github.com/openfoodfacts/search-a-licious/commit/e43e1a2c947cd10ae4624c6291d0a3bda0ce1a89))
* use luqum SchemaAnalyzer to build elasticsearch query builder ([b70bbc9](https://github.com/openfoodfacts/search-a-licious/commit/b70bbc99c8abac4413809906727559e404594e5e))
* use Python 3.11 in Dockerfile ([fbbfd6b](https://github.com/openfoodfacts/search-a-licious/commit/fbbfd6ba34125af8ebc3dbe515264d5295169e42))
* use specific User-Agent ([31a947e](https://github.com/openfoodfacts/search-a-licious/commit/31a947e6972e51ce95696f8770ee67fd05f14149))
* use workaround to fastapi bug ([0697c56](https://github.com/openfoodfacts/search-a-licious/commit/0697c564804630c91b83abf99dd7b03d25871298))
