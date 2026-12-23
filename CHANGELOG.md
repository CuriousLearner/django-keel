# Changelog

All notable changes to django-keel are documented in this file, and the project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html). Entries after
0.1.0 are written by [release-please](https://github.com/googleapis/release-please)
from the Conventional Commit titles of merged pull requests.

## [0.3.0](https://github.com/CuriousLearner/django-keel/compare/v0.2.0...v0.3.0) (2026-12-22)


### Bug Fixes

* **template:** aggregate Prometheus metrics across Gunicorn workers ([#204](https://github.com/CuriousLearner/django-keel/issues/204)) ([bf1176d](https://github.com/CuriousLearner/django-keel/commit/bf1176dc75afecac590c86f1a2a88b991f4d6668))
* **template:** back up Aurora, fit ALB names and fill the ECS dashboard ([#220](https://github.com/CuriousLearner/django-keel/issues/220)) ([572424d](https://github.com/CuriousLearner/django-keel/commit/572424d1fac59f1aeb0c5da55239ec1ea3f4d430))
* **template:** bind local compose services to localhost ([#180](https://github.com/CuriousLearner/django-keel/issues/180)) ([99f34fb](https://github.com/CuriousLearner/django-keel/commit/99f34fbaa48afe4462d63083df2e53ec9a411358))
* **template:** build valid AWS resource names from the project slug ([#182](https://github.com/CuriousLearner/django-keel/issues/182)) ([1c92d4e](https://github.com/CuriousLearner/django-keel/commit/1c92d4ed9312b3fcaac8c033f2741cc3385fcc95))
* **template:** cancel basic-mode subscriptions at the end of the billing period ([#192](https://github.com/CuriousLearner/django-keel/issues/192)) ([5c873d4](https://github.com/CuriousLearner/django-keel/commit/5c873d461074ff2796d3777fe5092875655d4073))
* **template:** charge the right amount in every currency and keep Stripe subscriptions in sync ([#255](https://github.com/CuriousLearner/django-keel/issues/255)) ([e176986](https://github.com/CuriousLearner/django-keel/commit/e176986b980f1c165f07c3dbb06ad2ff01a71483))
* **template:** close billing gaps at checkout and team deletion ([#229](https://github.com/CuriousLearner/django-keel/issues/229)) ([1361b24](https://github.com/CuriousLearner/django-keel/commit/1361b24e272bf163ef3bac9794b93c0f6b7888ed))
* **template:** close team role escalation and membership edge cases ([#216](https://github.com/CuriousLearner/django-keel/issues/216)) ([147fc00](https://github.com/CuriousLearner/django-keel/commit/147fc009f817a906b36d2ae91523c882f9c1a12b))
* **template:** connect the advanced Stripe webhook handlers ([#199](https://github.com/CuriousLearner/django-keel/issues/199)) ([2c6d642](https://github.com/CuriousLearner/django-keel/commit/2c6d6420613444e8cb11d48269b68c3e0b50ca96))
* **template:** count rate limits per client behind the reverse proxy ([#230](https://github.com/CuriousLearner/django-keel/issues/230)) ([af924a0](https://github.com/CuriousLearner/django-keel/commit/af924a0533d7ac4895ff8b37776bf1faed5f52cd))
* **template:** create the ECS service after the listener that forwards to it ([#254](https://github.com/CuriousLearner/django-keel/issues/254)) ([a406026](https://github.com/CuriousLearner/django-keel/commit/a406026801f845c8ec0f0f2fe6a74262521c3738))
* **template:** derive every infrastructure name from one DNS-safe slug ([#208](https://github.com/CuriousLearner/django-keel/issues/208)) ([9482f23](https://github.com/CuriousLearner/django-keel/commit/9482f2341e9904b423dd02f517c7427aef923774))
* **template:** derive Kubernetes resource names from a DNS-safe slug ([#179](https://github.com/CuriousLearner/django-keel/issues/179)) ([d57fe9f](https://github.com/CuriousLearner/django-keel/commit/d57fe9f81b783827f3887caa5c5e6c1f3900c904))
* **template:** describe the ECS deploy workflow's AWS access keys accurately ([#221](https://github.com/CuriousLearner/django-keel/issues/221)) ([01e345f](https://github.com/CuriousLearner/django-keel/commit/01e345fee82fbea039f62fb323194564b47cf55e))
* **template:** drop the sentry-sdk django extra that no longer exists ([#207](https://github.com/CuriousLearner/django-keel/issues/207)) ([26160b8](https://github.com/CuriousLearner/django-keel/commit/26160b8b2a1b67e60026ef0750ee22168756ddee))
* **template:** enforce 2FA on every login and require a verified email for JWT ([#175](https://github.com/CuriousLearner/django-keel/issues/175)) ([67fc3e8](https://github.com/CuriousLearner/django-keel/commit/67fc3e8eeefab7474acb02eb4a6633b29be78c01))
* **template:** finish invitations and checkouts that start signed out ([#248](https://github.com/CuriousLearner/django-keel/issues/248)) ([845d003](https://github.com/CuriousLearner/django-keel/commit/845d0038082ea7b890f03327b3c5f6ab06bf7688))
* **template:** fit Aurora snapshot names and remove the ECS script's broken rollback ([#235](https://github.com/CuriousLearner/django-keel/issues/235)) ([506bbff](https://github.com/CuriousLearner/django-keel/commit/506bbff1d4680c03a2620fa12d01e3cbc2aff020))
* **template:** give Helm pods time to start and precompile the image's bytecode ([#243](https://github.com/CuriousLearner/django-keel/issues/243)) ([71f5d1b](https://github.com/CuriousLearner/django-keel/commit/71f5d1b625fd1cd755289b168b26251da3ba3d43))
* **template:** give paying subscribers their plan's features and limits ([#189](https://github.com/CuriousLearner/django-keel/issues/189)) ([2706789](https://github.com/CuriousLearner/django-keel/commit/27067898929b2be65d551d169c05ae972e05236f))
* **template:** give the Helm chart the ConfigMap its pods need ([#234](https://github.com/CuriousLearner/django-keel/issues/234)) ([c46d563](https://github.com/CuriousLearner/django-keel/commit/c46d563e9f9f557b331fbd9bd1f1867c31a1b202))
* **template:** handle Stripe errors on every supported stripe release ([#197](https://github.com/CuriousLearner/django-keel/issues/197)) ([0d872f7](https://github.com/CuriousLearner/django-keel/commit/0d872f721f763e26f243d3c5deb3d5890ad057ee))
* **template:** keep a Fly.io deployment in one region and a live app's secret key ([#257](https://github.com/CuriousLearner/django-keel/issues/257)) ([7d50a48](https://github.com/CuriousLearner/django-keel/commit/7d50a48f4d1804c754da96c25ea7b0e6cf1d3b7b))
* **template:** keep ECS deploy script state per environment and fix rollback ([#222](https://github.com/CuriousLearner/django-keel/issues/222)) ([f2dccd8](https://github.com/CuriousLearner/django-keel/commit/f2dccd860263044f6370c7dc728655146331223d))
* **template:** keep Prometheus metrics off the public internet ([#187](https://github.com/CuriousLearner/django-keel/issues/187)) ([1064d6c](https://github.com/CuriousLearner/django-keel/commit/1064d6ce68efb50233a0b6201b66458d2802e3c8))
* **template:** keep punctuation in answers from breaking generated files ([#227](https://github.com/CuriousLearner/django-keel/issues/227)) ([52e55fa](https://github.com/CuriousLearner/django-keel/commit/52e55fa3ec5f68fb8f393707ec8c04a0bb2e0881))
* **template:** keep secrets and database dumps out of images and git ([#169](https://github.com/CuriousLearner/django-keel/issues/169)) ([5440cf7](https://github.com/CuriousLearner/django-keel/commit/5440cf73fddaba4ee94aab86859c6aab7e79e732))
* **template:** keep team subscriptions consistent ([#198](https://github.com/CuriousLearner/django-keel/issues/198)) ([223dab0](https://github.com/CuriousLearner/django-keel/commit/223dab0e798ea3f8f2f39774a1364dc314dc9cb0))
* **template:** keep Terraform's ECS task definition when old ones are cleaned up ([#260](https://github.com/CuriousLearner/django-keel/issues/260)) ([f650022](https://github.com/CuriousLearner/django-keel/commit/f6500227ba8c82736e849617860134eeeba69966))
* **template:** keep the Fly.io deploy token away from pull request code ([#196](https://github.com/CuriousLearner/django-keel/issues/196)) ([1e5cd01](https://github.com/CuriousLearner/django-keel/commit/1e5cd01ff62967098528756f26becfbc60fe44e1))
* **template:** keep the Render database off the plan Render deletes ([#231](https://github.com/CuriousLearner/django-keel/issues/231)) ([931df24](https://github.com/CuriousLearner/django-keel/commit/931df246168fa0eb01a543732cdcf2e020371638))
* **template:** keep uploaded media private ([#193](https://github.com/CuriousLearner/django-keel/issues/193)) ([83a32a9](https://github.com/CuriousLearner/django-keel/commit/83a32a99e87272690ad07f9636874c71b655db26))
* **template:** leave the Sentry DSN empty in .env.example ([#201](https://github.com/CuriousLearner/django-keel/issues/201)) ([7e7b71e](https://github.com/CuriousLearner/django-keel/commit/7e7b71e3c1d2c45a56a705f2894805e53d87119d))
* **template:** let Celery projects without Redis run their tests and CI ([#238](https://github.com/CuriousLearner/django-keel/issues/238)) ([1e5a7f2](https://github.com/CuriousLearner/django-keel/commit/1e5a7f24aef5962801abf3b40ae6b58d72c8bf8b))
* **template:** let ECS projects named "Internal ..." create their load balancer ([#245](https://github.com/CuriousLearner/django-keel/issues/245)) ([ef85e39](https://github.com/CuriousLearner/django-keel/commit/ef85e391fbe7b925912e8b202737c40e208114ac))
* **template:** let the app server handle shutdown signals ([#167](https://github.com/CuriousLearner/django-keel/issues/167)) ([62c8bf6](https://github.com/CuriousLearner/django-keel/commit/62c8bf64c7cfb321d498504aea68a4b4aa6cc91f))
* **template:** let the generated CI scan the image it builds ([#212](https://github.com/CuriousLearner/django-keel/issues/212)) ([0d9760b](https://github.com/CuriousLearner/django-keel/commit/0d9760b5fa8aabe3a52e76f1e964694dcf05a2bd))
* **template:** make health checks pass behind load balancers and probes ([#195](https://github.com/CuriousLearner/django-keel/issues/195)) ([4b946da](https://github.com/CuriousLearner/django-keel/commit/4b946dac77a72be362e3c6ea2fbdeed07237bd64))
* **template:** make Stripe checkout work on the current API version and survive a double click ([#253](https://github.com/CuriousLearner/django-keel/issues/253)) ([41f1bde](https://github.com/CuriousLearner/django-keel/commit/41f1bde13c774e86f0f63133779b385529cd5cf8))
* **template:** make the Ansible playbook work on a fresh host ([#194](https://github.com/CuriousLearner/django-keel/issues/194)) ([46ff366](https://github.com/CuriousLearner/django-keel/commit/46ff3667d3a82bba4f33b6071ef13a6cc33da898))
* **template:** make the ECS deploy pipeline ship new builds ([#186](https://github.com/CuriousLearner/django-keel/issues/186)) ([cd12c51](https://github.com/CuriousLearner/django-keel/commit/cd12c51f5c06675ed099097374cda61cce979dbe))
* **template:** make the Fly.io deploy script and workflow work with current flyctl ([#237](https://github.com/CuriousLearner/django-keel/issues/237)) ([ebf41ce](https://github.com/CuriousLearner/django-keel/commit/ebf41ce4e64a0bb00ff66c0e45aaa64b5c963530))
* **template:** make the Justfile beat and YAML validation recipes work ([#210](https://github.com/CuriousLearner/django-keel/issues/210)) ([9414e1b](https://github.com/CuriousLearner/django-keel/commit/9414e1bdd1a96d90aa05c8fa1f9f701146687262))
* **template:** make the Justfile's infrastructure checks fail on errors ([#213](https://github.com/CuriousLearner/django-keel/issues/213)) ([b21b09a](https://github.com/CuriousLearner/django-keel/commit/b21b09a79923de5c181f3212efb90e5ddf801103))
* **template:** make the Render Blueprint deploy as generated ([#190](https://github.com/CuriousLearner/django-keel/issues/190)) ([47399a4](https://github.com/CuriousLearner/django-keel/commit/47399a499b6a7ae4b2b144c72d2a6981935efeb8))
* **template:** only team owners can start a checkout for their team ([#168](https://github.com/CuriousLearner/django-keel/issues/168)) ([12a703d](https://github.com/CuriousLearner/django-keel/commit/12a703d3a8784c94b692bd0704411cb943e5440e))
* **template:** query the metrics django-prometheus exports in the Grafana dashboard ([#206](https://github.com/CuriousLearner/django-keel/issues/206)) ([86d21e7](https://github.com/CuriousLearner/django-keel/commit/86d21e71fe97b80dfb9be31c71a8699a8539ab33))
* **template:** reconnect to the database in Temporal activities ([#226](https://github.com/CuriousLearner/django-keel/issues/226)) ([15a5520](https://github.com/CuriousLearner/django-keel/commit/15a5520fc2604665f1edac01090452e43bbda6fc))
* **template:** redeploy Celery and deploy one environment per ECS run ([#217](https://github.com/CuriousLearner/django-keel/issues/217)) ([7ae87d5](https://github.com/CuriousLearner/django-keel/commit/7ae87d5d3672a64bfcca12ed2d3c94d52be0cc4c))
* **template:** refuse JWT-only login for new projects with teams, billing or GraphQL ([#239](https://github.com/CuriousLearner/django-keel/issues/239)) ([dd8fc74](https://github.com/CuriousLearner/django-keel/commit/dd8fc74bbda0e8746c87ff84b739beb4178b4ab6))
* **template:** refuse slugs too long for the database names on AWS and Kubernetes ([#259](https://github.com/CuriousLearner/django-keel/issues/259)) ([5fb6c36](https://github.com/CuriousLearner/django-keel/commit/5fb6c36a0cf14111be84cf71698953f03809126e))
* **template:** refuse to start production without a secret key or database URL ([#191](https://github.com/CuriousLearner/django-keel/issues/191)) ([6befc21](https://github.com/CuriousLearner/django-keel/commit/6befc21d375cc96584fcc9b291d622270c767641))
* **template:** repair generated tests and run an all-options project in CI ([#218](https://github.com/CuriousLearner/django-keel/issues/218)) ([2b5a78c](https://github.com/CuriousLearner/django-keel/commit/2b5a78cc10f599be43f8c905d1e525c3dde26d53))
* **template:** require authentication for API endpoints by default ([#232](https://github.com/CuriousLearner/django-keel/issues/232)) ([ec1c8c3](https://github.com/CuriousLearner/django-keel/commit/ec1c8c3ef8be2c68d887fc6dfea9f1cc0d99cda1))
* **template:** require authentication in the example GraphQL schema ([#166](https://github.com/CuriousLearner/django-keel/issues/166)) ([e8a0f74](https://github.com/CuriousLearner/django-keel/commit/e8a0f742c3f1230558a08af5031f9f745d5ebf36))
* **template:** run Celery and install locked dependencies in the Ansible deploy ([#209](https://github.com/CuriousLearner/django-keel/issues/209)) ([7bb6bca](https://github.com/CuriousLearner/django-keel/commit/7bb6bcaeb3f3cd55368bf22ee228ce445ba4889e))
* **template:** run local Celery commands with the development settings ([#203](https://github.com/CuriousLearner/django-keel/issues/203)) ([df3df28](https://github.com/CuriousLearner/django-keel/commit/df3df28b08c7c5af1c2fe920e35a76b5eed082e4))
* **template:** run migrations in a Helm pre-install and pre-upgrade hook ([#181](https://github.com/CuriousLearner/django-keel/issues/181)) ([6b588a4](https://github.com/CuriousLearner/django-keel/commit/6b588a4ee869c92f4467367abbe0ac3250c2615a))
* **template:** run one Fly.io deploy at a time and tag errors with their release ([#252](https://github.com/CuriousLearner/django-keel/issues/252)) ([21acab9](https://github.com/CuriousLearner/django-keel/commit/21acab96342f4d6f727ad40d010a8802db181fde))
* **template:** run the Temporal worker in the configured namespace ([#184](https://github.com/CuriousLearner/django-keel/issues/184)) ([b26a86a](https://github.com/CuriousLearner/django-keel/commit/b26a86ac96fe2cb61e39a533fc11c42072e8ba8f))
* **template:** send anonymous users from billing decorators to LOGIN_URL ([#225](https://github.com/CuriousLearner/django-keel/issues/225)) ([c5f8115](https://github.com/CuriousLearner/django-keel/commit/c5f811565351d38a14fbd5b722f8e3ce86748a5f))
* **template:** send team seat counts to Stripe instead of crashing ([#250](https://github.com/CuriousLearner/django-keel/issues/250)) ([e813d67](https://github.com/CuriousLearner/django-keel/commit/e813d67b77b4d5af628ef4b62ca357ea780a567a))
* **template:** send the CSRF token with htmx requests ([#183](https://github.com/CuriousLearner/django-keel/issues/183)) ([3a2298f](https://github.com/CuriousLearner/django-keel/commit/3a2298f670e85e852697fa0230cfe31ee648cbfb))
* **template:** send users to the home page after they sign in ([#246](https://github.com/CuriousLearner/django-keel/issues/246)) ([790ecc3](https://github.com/CuriousLearner/django-keel/commit/790ecc3677d7003d275fa80d161f0c5e8a69bbb9))
* **template:** serialize ECS deploys and let a production deploy be re-run ([#223](https://github.com/CuriousLearner/django-keel/issues/223)) ([c89d4f8](https://github.com/CuriousLearner/django-keel/commit/c89d4f8eba7ed92b534e726370373b32de85b4ff))
* **template:** serve the API docs UI from the app's own static files ([#173](https://github.com/CuriousLearner/django-keel/issues/173)) ([b378865](https://github.com/CuriousLearner/django-keel/commit/b37886542ca6e1a72eeaff42fa3747c84f960489))
* **template:** set the django-alive floor to a published release ([#202](https://github.com/CuriousLearner/django-keel/issues/202)) ([84debfc](https://github.com/CuriousLearner/django-keel/commit/84debfc1d6f9388b8082f88c6d92e87d2abb8995))
* **template:** show Celery worker logs under production settings ([#214](https://github.com/CuriousLearner/django-keel/issues/214)) ([a593fc1](https://github.com/CuriousLearner/django-keel/commit/a593fc1168d01f6b7d27d3bdde4658283a9db09b))
* **template:** stop collecting static files in the Render pre-deploy step ([#211](https://github.com/CuriousLearner/django-keel/issues/211)) ([e4f5238](https://github.com/CuriousLearner/django-keel/commit/e4f523809a020887ae30c11fbba26c30a72c3413))
* **template:** stop ECS Terraform reverting deploys and fit long resource names ([#224](https://github.com/CuriousLearner/django-keel/issues/224)) ([4a5148c](https://github.com/CuriousLearner/django-keel/commit/4a5148c43c289c169db2b7d543465062087495f9))
* **template:** stop emptying the search index on every deploy ([#236](https://github.com/CuriousLearner/django-keel/issues/236)) ([4c98615](https://github.com/CuriousLearner/django-keel/commit/4c986157eba921ab70b366c7b25df3cc7a71c8cd))
* **template:** stop impersonation privilege escalation ([#170](https://github.com/CuriousLearner/django-keel/issues/170)) ([b90e9bc](https://github.com/CuriousLearner/django-keel/commit/b90e9bcb8c910197eaa72f2669bd13bc57c660b3))
* **template:** stop leaking database connections under ASGI ([#177](https://github.com/CuriousLearner/django-keel/issues/177)) ([b1805c4](https://github.com/CuriousLearner/django-keel/commit/b1805c46e753148778d3057bcf90f4c248816506))
* **template:** stop shipping placeholder secrets in the Kustomize prod overlay ([#174](https://github.com/CuriousLearner/django-keel/issues/174)) ([906bc24](https://github.com/CuriousLearner/django-keel/commit/906bc247bbefa9ef1a6abc2a7b7f6b94bbb91306))
* **template:** stop the Sentry release step from failing a good ECS deploy ([#240](https://github.com/CuriousLearner/django-keel/issues/240)) ([a52dbee](https://github.com/CuriousLearner/django-keel/commit/a52dbeed3f613e56d73ff43f3917d576b4a50485))
* **template:** store subscriptions from Stripe webhooks in basic mode ([#176](https://github.com/CuriousLearner/django-keel/issues/176)) ([8764afd](https://github.com/CuriousLearner/django-keel/commit/8764afd52cf27207084e40524ed10870b18277ac))
* **template:** suggest and accept only slugs that give valid infrastructure names ([#241](https://github.com/CuriousLearner/django-keel/issues/241)) ([0656f87](https://github.com/CuriousLearner/django-keel/commit/0656f871d0f725700b7ac430eb3bdb26d6cd9df8))
* **template:** tag ECS errors with their Sentry release and make the key without Django ([#251](https://github.com/CuriousLearner/django-keel/issues/251)) ([eb35f6a](https://github.com/CuriousLearner/django-keel/commit/eb35f6ab74ef0e33fb6ff4757451cf730eeb1162))
* **template:** wire Redis, Celery, Stripe and Sentry settings into ECS tasks ([#172](https://github.com/CuriousLearner/django-keel/issues/172)) ([df035b9](https://github.com/CuriousLearner/django-keel/commit/df035b9bb1167263f911b5341fa500a6622d4ae5))


### Documentation

* correct stale deployment guide details ([#215](https://github.com/CuriousLearner/django-keel/issues/215)) ([1dcf495](https://github.com/CuriousLearner/django-keel/commit/1dcf4956c7c686caba2c605f2e391d46fb86a7d4))
* correct the Fly.io guides and the free-tier claims ([#256](https://github.com/CuriousLearner/django-keel/issues/256)) ([209fedb](https://github.com/CuriousLearner/django-keel/commit/209fedb2976bb738a6f2f7d4c0fc4a97e881874d))
* fix deployment commands and guide steps that fail when followed ([#244](https://github.com/CuriousLearner/django-keel/issues/244)) ([c83f455](https://github.com/CuriousLearner/django-keel/commit/c83f455f51b48d0df1b313a5fc969a51333a8e6d))
* fix the copier copy and update instructions ([#261](https://github.com/CuriousLearner/django-keel/issues/261)) ([ff86c63](https://github.com/CuriousLearner/django-keel/commit/ff86c6326258857e2afa488c21abb27ce07f7974))
* fix the Python version mentions on the API options page ([#205](https://github.com/CuriousLearner/django-keel/issues/205)) ([1794206](https://github.com/CuriousLearner/django-keel/commit/179420696468e3714a80452804861625db4d2530))
* **template:** describe GitHub workflows only in projects that have them ([#258](https://github.com/CuriousLearner/django-keel/issues/258)) ([c54e95c](https://github.com/CuriousLearner/django-keel/commit/c54e95c2d867e65f42c7fe9062f56d9a083eac55))
* **template:** document purging expired JWT refresh tokens ([#233](https://github.com/CuriousLearner/django-keel/issues/233)) ([8d33a64](https://github.com/CuriousLearner/django-keel/commit/8d33a64aa004f351dee8bc54621e0294399ade53))
* **template:** say that production sign-up needs a mail server ([#242](https://github.com/CuriousLearner/django-keel/issues/242)) ([fbcd2e3](https://github.com/CuriousLearner/django-keel/commit/fbcd2e32a742f86c392af506bc634bba3119a829))


### Continuous Integration

* don't fail the link check when a site refuses automated requests ([#247](https://github.com/CuriousLearner/django-keel/issues/247)) ([b1447c7](https://github.com/CuriousLearner/django-keel/commit/b1447c71542b05cf1a986b9608a51fc1bcd0d72c))
* drop the substring secret grep from PR validation ([#200](https://github.com/CuriousLearner/django-keel/issues/200)) ([4855e11](https://github.com/CuriousLearner/django-keel/commit/4855e11107387397c4e4c3cfdbd4e489dd52ee7b))
* replace checks that cannot fail ([#219](https://github.com/CuriousLearner/django-keel/issues/219)) ([ebda3ce](https://github.com/CuriousLearner/django-keel/commit/ebda3ce59d6e94fb7b9b0fd9bb6a4fa1e5ffeaa1))
* restrict workflow token permissions in the repo and generated projects ([#228](https://github.com/CuriousLearner/django-keel/issues/228)) ([1e56562](https://github.com/CuriousLearner/django-keel/commit/1e56562482b6a05dc0886124d410ff38d21802a5))
* skip opensource.org in the docs link check ([#188](https://github.com/CuriousLearner/django-keel/issues/188)) ([764479a](https://github.com/CuriousLearner/django-keel/commit/764479aedccdecfff5633b2e9d32d420157c6687))


### Code Refactoring

* **template:** use waffle's built-in flag gates ([#178](https://github.com/CuriousLearner/django-keel/issues/178)) ([3a55682](https://github.com/CuriousLearner/django-keel/commit/3a55682d05c862c53dae488659bcbcba5a82281b))


### Miscellaneous Chores

* **template:** remove dead settings and views ([#171](https://github.com/CuriousLearner/django-keel/issues/171)) ([97a49ff](https://github.com/CuriousLearner/django-keel/commit/97a49ff432c1b146feab33148950876353e6c729))

## [0.2.0](https://github.com/CuriousLearner/django-keel/compare/v0.1.0...v0.2.0) (2026-12-18)


### Features

* **template:** add Django 6.1 and Python 3.15 choices ([#156](https://github.com/CuriousLearner/django-keel/issues/156)) ([4471b7e](https://github.com/CuriousLearner/django-keel/commit/4471b7ea04226e33fce6849b1cbc9cca465032cb))
* **template:** make Django classes subscriptable at runtime ([#153](https://github.com/CuriousLearner/django-keel/issues/153)) ([3fef98f](https://github.com/CuriousLearner/django-keel/commit/3fef98f7f5e2a6835e9ae1749b3057a37470cf87))
* **template:** move generated projects to PostgreSQL 18 ([#154](https://github.com/CuriousLearner/django-keel/issues/154)) ([c609cc6](https://github.com/CuriousLearner/django-keel/commit/c609cc6db11f9a1ad6a02f897ee5016e75bce1de))


### Bug Fixes

* **template:** make the generated 2FA test suite pass ([#160](https://github.com/CuriousLearner/django-keel/issues/160)) ([6dcd8d8](https://github.com/CuriousLearner/django-keel/commit/6dcd8d846674050e6cb473a07b2e4d82fdb09d63))
* **template:** record the template source and every answer for copier update ([#161](https://github.com/CuriousLearner/django-keel/issues/161)) ([4b61f4f](https://github.com/CuriousLearner/django-keel/commit/4b61f4f8bd085bd824c64bb2b01f1c2551041064))
* **template:** run the htmx-tailwind frontend under the strict CSP ([#157](https://github.com/CuriousLearner/django-keel/issues/157)) ([ff3d277](https://github.com/CuriousLearner/django-keel/commit/ff3d2774085d186fc1c090eac787232b2135bcaf))
* **template:** soft-delete teams submitted through the delete form ([#159](https://github.com/CuriousLearner/django-keel/issues/159)) ([8114e5f](https://github.com/CuriousLearner/django-keel/commit/8114e5f65257f57deea337cecb0b7ed67e02255a))


### Documentation

* **template:** fix the generated local setup steps ([#162](https://github.com/CuriousLearner/django-keel/issues/162)) ([19f61da](https://github.com/CuriousLearner/django-keel/commit/19f61da6b5bc28a561c53826cdc5c1c57dc629fd))


### Build System

* replace mypy with ty for type checking ([#155](https://github.com/CuriousLearner/django-keel/issues/155)) ([bdebf5d](https://github.com/CuriousLearner/django-keel/commit/bdebf5dde7487f11abd9da5309e2e4e9df7dd868))
* replace pre-commit with prek ([#152](https://github.com/CuriousLearner/django-keel/issues/152)) ([5fce679](https://github.com/CuriousLearner/django-keel/commit/5fce6792e4bb3c52c40ba66284ef0ee307d1df04))


### Continuous Integration

* build and boot the generated production image ([#164](https://github.com/CuriousLearner/django-keel/issues/164)) ([3a7f9b1](https://github.com/CuriousLearner/django-keel/commit/3a7f9b1a4abf4524c9ed779f2a2065eef6148b8d))
* pin actions to commit SHAs and add a 7-day dependency cooldown ([#158](https://github.com/CuriousLearner/django-keel/issues/158)) ([036b581](https://github.com/CuriousLearner/django-keel/commit/036b58180301605ffdb672e932988f040f10c63f))
* tag releases from conventional commits with release-please ([#163](https://github.com/CuriousLearner/django-keel/issues/163)) ([a42bb8b](https://github.com/CuriousLearner/django-keel/commit/a42bb8b58a5772d4ee1880c082ba04ede5868c84))

## [0.1.0]

### Added

#### Core Features
- Copier-based Django project template with flexible configuration options
- Django 5.2/6.0 with Python 3.12/3.13/3.14 support
- Multiple package managers: uv, Poetry
- Split settings structure: base, dev, test, prod
- 12-Factor App compliance with environment-based configuration

#### API & Frontend Options
- API frameworks: Django REST Framework, Strawberry GraphQL, both, or none
- Frontend: HTMX + Tailwind CSS, Next.js, or headless
- Frontend bundling for HTMX+Tailwind: Vite (production-ready) or CDN (prototyping only)
- Authentication: django-allauth, JWT, or both

#### Background Task Processing
- **Celery**: Traditional async tasks with Redis broker and Celery Beat
- **Temporal**: Durable workflow orchestration for complex multi-step processes
- **Both**: Use Celery and Temporal together for different use cases
- **None**: Skip background task setup entirely

#### Deployment Platforms
- **Kubernetes**: Enterprise-scale with Helm charts and Kustomize overlays
- **AWS ECS Fargate**: Serverless containers with Terraform
- **Fly.io**: Global edge deployment with automatic SSL
- **Render**: One-click PaaS deployment from GitHub
- **AWS EC2**: Full control VMs with Ansible provisioning
- **Docker**: Universal container deployment with docker-compose

#### Optional Features
- Django Channels for WebSockets
- Stripe payment integration with billing app
- Two-factor authentication with django-otp
- Internationalization with django-parler
- Search: PostgreSQL Full-Text or OpenSearch
- Storage: Local (Whitenoise), AWS S3, GCS, or Azure

#### Observability
- Three levels: minimal, standard, full
- Structured JSON logging
- Sentry error tracking
- OpenTelemetry instrumentation
- Prometheus metrics
- Health check endpoints with django-alive

#### Security
- SOPS config scaffold for encrypted secrets management
- Security profiles: standard or strict
- Content Security Policy with django-csp (security_profile=strict)

#### Development Tools
- Ruff for linting and formatting
- mypy for type checking
- pre-commit hooks
- pytest test suite
- Justfile with common developer and infrastructure tasks
- Infrastructure validation commands

#### CI/CD
- GitHub Actions workflow template
- GitLab CI workflow template
- Python + Django version matrix testing to verify all supported combinations

#### Version Support
- Django 5.2 and 6.0 support
- Python 3.12, 3.13, and 3.14 support

#### Documentation
- ReadTheDocs integration with MkDocs Material theme
- Getting started guides
- Feature comparison tables
- Deployment guides for all platforms
- Background tasks decision guide
- Contributing guidelines

### Changed
- Background tasks configuration: `background_tasks` parameter with options: "celery", "temporal", "both", or "none"
- `copier.yml` UX enhancements:
  - Choice fields now display user-friendly labels instead of raw values
  - `project_name` and `project_description` use placeholders with non-empty validators
  - `deployment_targets` converted to multiselect field

### Fixed
- Docker development on Linux: Use host user's UID/GID in docker-compose to prevent permission errors with volume mounts
- Clarified development workflow documentation to distinguish Docker vs local development approaches
