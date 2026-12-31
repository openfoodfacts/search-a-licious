# How to update the index

As you use search-a-licious, you will first import the data,
but then, you might need to update the index to keep it up to date with the latest data.

There are two strategies to update the index:
* either you push events to the redis stream, and search-a-licious update the index continuously
* either you update the index from time to time using a new import of whole dataset

## First import

First import will populate Elasticsearch index with all the data.

See [*initial import* section in tutorial](./tutorial.md#initial-import)
and [`import` reference documentation](../devs/ref-python/cli.html#python3-m-app-import)

It's important to note that if you don't use the *continous updates* strategy,
you need to use `--skip-updates` option.

A document that can not be prepared or indexed is skipped, not fatal.
It is logged and counted, and the command exits with a non-zero code if there was any.

## Continuous updates

To have continuous updates, you need to push events to the redis stream.

Normally this will be done by your application.

On each update/removal/etc. it must push events with at least:
* the document id
* and eventually more info (if you need them to filter out items, for example).

Of course you can also imagine to push events from another service,
if you have another way of getting changes, but this part is up to you.

Then you just have to run the `updater` container that comes in the docker-compose configuration.
```bash
docker-compose up -d updater
```

This will continuously fetch updates from the event stream, and update the index accordingly.

For Open Food Facts, the stream is `product_updates`, which Product Opener uses for
the products of all types. An event naming a `product_type` other than `food` removes
the product from the index, without fetching it. An event with no type is handled
as a food one.

### Several indexes

One daemon keeps all your indexes up to date. Give each index its own
`redis_stream_name` (two indexes can not share a stream). An index without one
receives no continuous update.

An index that is still empty, and has no checkpoint yet, does not delay the others:
its stream is read once the index has been imported (this is checked about every minute).

While an event can not be processed because of a temporary error, the daemon
waits before retrying, and reads no stream during that time.

### Several streams and priorities

An index can have more streams than `redis_stream_name`, for instance one for
bulk updates, that must not delay the other updates:

```yaml
redis_stream_name: product_updates
redis_streams:
  - name: product_updates_bulk
    priority: 1
```

`0`, the default, is the highest priority, and the one of `redis_stream_name`.
A stream is read only when all the streams with a smaller number, of any index,
have no event to process. So:

* an update published while a stream of lower priority is being processed waits
  at most for the batch in progress (up to 100 events of each stream in it) ;
* a stream of lower priority is not read at all as long as the ones of higher
  priority keep having events.

As an event of lower priority can be processed after a more recent one, it should
only tell which document changed. The document is then fetched in its current state,
but an event removing a document by itself (for Open Food Facts, `"action": "deleted"`
or another `product_type`) is applied even if the document has been created again
since.

An import applies the updates of all the streams of the index to the new one.

### Update daemon checkpoints

The daemon records its position in the event stream in Redis, after each handled event:

* the key is `searchalicious:checkpoint:<stream name>:<index name>`,
  where the index name is the index (alias) the events are written to
  (each stream has therefore its own checkpoint) ;
* the value is the Redis stream ID of the last handled event.

When the daemon restarts (deployment, crash, Elasticsearch or Redis outage),
it resumes from this checkpoint, so events published while it was not running are not lost.
Transient errors are retried with an exponential backoff instead of crashing the process.

If there is no checkpoint yet (first run, or after deleting the key),
the daemon starts from the most recent document of the index, using
the [`last_modified_field_name` from the configuration](./ref-config/searchalicious-config-schema.html#indices_additionalProperties_index_last_modified_field_name),
to compute the ID the [redis stream](./ref-config/searchalicious-config-schema.html#indices_additionalProperties_redis_stream_name)
(this is why `last_modified_field_name` must be a timestamp,
and the redis stream IDs must be time based)

Hence, an index must be populated before its stream can be read.
**If the index is empty, the daemon waits for it to be filled** (by an import),
checking regularly, instead of skipping the events published until then.
It processes no event of that stream until the index has at least one document.

A successful import (`import` command, unless `--skip-updates` is used)
moves the checkpoint to the most recent imported document,
so the daemon does not replay events that the import already took into account.

To force the daemon to start again from the most recent indexed document,
* first stop all updates daemons
* then delete the key.
  
  For this use `redis-cli` on your redis instance, with:
  ```
  # replace <stream name> and <index name> with your values
  DEL searchalicious:checkpoint:<stream name>:<index name>
  ```
* restart updates daemons

### Monitoring the update daemon

Besides its checkpoint, the daemon stores some information about its processing in Redis,
under the key `searchalicious:updates_state:<stream name>:<index name>` (a hash):

* `last_read_id`: the Redis stream ID of the last event the daemon read ;
* `pending_events`: how many events the daemon has read and still has to process.

This state is informational only: writing it is throttled (at most once every 10 seconds,
plus once when the stream is quiet and on shutdown) and a failure to record it never
affects the indexing of the events.

It is reported by the `/health` API endpoint, in the `update-daemon-state` check
(these fields never change the health status of the API):

```json
{
  "update-daemon-state": {
    "streams": [
      {
        "index": "off",
        "stream": "product_updates",
        "last_read_id": "1762775912345-0",
        "last_message_timestamp_ms": 1762775912345,
        "last_message_age_seconds": 12.4,
        "pending_events": 4
      }
    ]
  }
}
```

`last_message_age_seconds` is computed when the endpoint is queried, from the timestamp of
`last_read_id`: **it keeps growing if the daemon stops**, which is the signal to watch
(beware that an idle stream naturally makes it grow as long as no event is published).
Note that the check result is cached by the health check library for about 30 seconds:
`last_message_age_seconds` is the age at the time reported in the `timestamp` field of
the `update-daemon-state` check result, not at the time of the request.
The fields are `null` if the daemon never recorded its state.

The same state is available in the Prometheus text format on the `/metrics` API endpoint,
to register in Prometheus and alert on. It is read from Redis at each request (no cache),
and the endpoint answers 503 if Redis can not be read:

```
# TYPE search_updates_last_message_age_seconds gauge
search_updates_last_message_age_seconds{index="off",stream="product_updates"} 12.4
# TYPE search_updates_pending_events gauge
search_updates_pending_events{index="off",stream="product_updates"} 4
```

A value the daemon never recorded has no series (it is not reported as zero).

## Updating the index from time to time with an export

Another way to update the index is to periodically re-import the all the data, or changed data.

This is less compelling to your users, but this might be the best way
if you are using an external database publishing changes on a regular bases.

For that you can use the [`import` command](../devs/ref-python/cli.html#python3-m-app-import),
with the `--skip-updates` option, and with the `--partial` option if you are importing only changed data
(otherwise it is advised to use the normal import process, which can be rolled-back (it create a new index)).

## Document fetcher and pre-processing

In the configuration, you can define a
[`document_fetcher`](./ref-config/searchalicious-config-schema.html#indices_additionalProperties_document_fetcher)
and a [`preprocessor`](./ref-config/searchalicious-config-schema.html#indices_additionalProperties_preprocessor) to transform the data.

Those are fully qualified dotted names to python classes.

`document_fetcher` is only used on continuous updates,
while `preprocessor` is used both on continuous updates and on initial import.

