# How to install search-a-licious


## Prerequisites

### Ensure mmap count is high enough

If you are on Linux, before running the services, you need to make sure that your [system mmap count is high enough for Elasticsearch to run](https://www.elastic.co/guide/en/elasticsearch/reference/current/vm-max-map-count.html). You can do this by running:

```console
sudo sysctl -w vm.max_map_count=262144
```

To make the change permanent, you need to add a line `vm.max_map_count=262144` to the `/etc/sysctl.conf` file and run the command `sudo sysctl -p` to apply the changes.
This will ensure that the modified value of `vm.max_map_count` is retained even after a system reboot. Without this step, the value will be reset to its default value after a reboot.

### Install docker and docker compose

search-a-licious uses docker and docker compose to manage the services it needs to run.
You will need to install both of these before you can use search-a-licious.

Once [docker](https://docs.docker.com/engine/install/) and [docker compose](https://docs.docker.com/compose/install/) are installed, clone the git repository locally.

## Settings

All configuration is passed to services via environment variables in a `.env` file. A sample `.env` file is provided in the repository, you will need to edit this file to suit your needs.

The only required change is to set the `CONFIG_PATH` variable to the path of your YAML configuration file. This file is used to configure the search-a-licious indexer and search services. See the [tutorial section on creating a configuration file](./tutorial.md#create-a-configuration-file).

If you want to see more about applications settings, see the [Reference for Settings](./ref-settings.md)

Look closely at each variable in the `.env` file.
You must at the very least:
* change `RESTART_POLICY` to `always`
  (by default, containers are not automatically restarted; using `always` helps services come back after crashes or host reboots, which is recommended for production deployments)
* change `COMPOSE_FILE` to `docker-compose.yml;docker/prod.yml;docker/monitor.yml` (monitor is optional but recommended)
* change `MEM_LIMIT` to set elasticsearch memory limit
* change `NGINX_BASIC_AUTH_USER_PASSWD` to an htpasswd-style value in the format `username:hashed_password` (not a plaintext password), for example: `admin:$apr1$example$abcdefghijklmnop`

Then you can either:
* rebuild the docker images by running `make build`
* use images from our github repository. For this,
  * edit the .env file and set `TAG` to the commit sha corresponding to the version you want to use

Our [CI file for deployment](https://github.com/openfoodfacts/search-a-licious/blob/main/.github/workflows/container-deploy.yml) might be of inspiration.

## Launching

You should now be able to start docker:

```console
docker compose up -d
```

> [!NOTE]
> You may encounter a permission error if your user is not part of the `docker` group.
> In that case you should set the `SUDO` env variable to `sudo`:
>
> ```console
> export SUDO=sudo
> make build
> ```

> [!NOTE]
> The update container may crash if it cannot connect to a Redis instance. Search-a-licious will continue to run; you only need Redis if you want continuous updates. See [How to update the index](./how-to-update-index.md)

## Using it

To understand what you can then do, continue with the [tutorial](./tutorial.md).