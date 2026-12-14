# Changelog

## [0.25.0](https://github.com/tollgate-ai/tollgate/compare/v0.24.0...v0.25.0) (2026-12-14)


### Features

* **diagram:** add the AWS Architecture Icons ([#226](https://github.com/tollgate-ai/tollgate/issues/226)) ([6e0c96d](https://github.com/tollgate-ai/tollgate/commit/6e0c96da23ce5b2a3e18f353ad5b231d9d5b20d2))

## [0.24.0](https://github.com/tollgate-ai/tollgate/compare/v0.23.0...v0.24.0) (2026-12-13)


### Features

* **core:** add the gate, the driver, the roles, and the lenses ([55dc45a](https://github.com/tollgate-ai/tollgate/commit/55dc45ab7694d23fec45da261f8f2fb211126659))
* **diagram:** add a viewer and brand assets, and redraw the diagrams ([62a378e](https://github.com/tollgate-ai/tollgate/commit/62a378eda88fc83db41bdc7b87ff835a4b603d0f))
* **diagram:** animate several gates and tickets, keep the dot on its lane, and guide motion ([#219](https://github.com/tollgate-ai/tollgate/issues/219)) ([60ef371](https://github.com/tollgate-ai/tollgate/commit/60ef3714f052e045fdf739e7fe459dd90cbc1bfb))
* **diagram:** draw every diagram from one asset pack ([cbe5f30](https://github.com/tollgate-ai/tollgate/commit/cbe5f30fefe739aa2ee0c9e5c8758c3ec26a68bc))


### Bug Fixes

* **driver:** route claims on existing tests to an amend, and record a ticket done by a hand merge ([1926573](https://github.com/tollgate-ai/tollgate/commit/19265735326ec99da056d600f884cee2baedbb7c))
* **gate:** judge kept tests from the newest main the try holds, check a try with its own harness change, and fail a review that did not read the whole change ([c83b369](https://github.com/tollgate-ai/tollgate/commit/c83b369359892feb04f32ee530d7b09a46225b51))
* **hooks:** restore the executable bit of guard.py and apply.sh ([aab84f4](https://github.com/tollgate-ai/tollgate/commit/aab84f43d381acc1d6f1542ed79883e82a9d4245))

## [0.23.0](https://github.com/tollgate-ai/tollgate/compare/v0.22.0...v0.23.0) (2026-12-13)


### Features

* **diagram:** add a viewer and brand assets, and redraw the diagrams ([9a43efa](https://github.com/tollgate-ai/tollgate/commit/9a43efa4350e074fade5e7d50b7f0dd8368e6484))


### Bug Fixes

* **hooks:** restore the executable bit of guard.py and apply.sh ([206815f](https://github.com/tollgate-ai/tollgate/commit/206815f0ab1ab68de1842886cf339a192babe23d))

## [0.22.0](https://github.com/tollgate-ai/tollgate/compare/v0.21.0...v0.22.0) (2026-12-13)


### Features

* **diagram:** draw every diagram from one asset pack ([c091e0f](https://github.com/tollgate-ai/tollgate/commit/c091e0f92d427ef2043539f951848b0d504c928f))

## [0.21.0](https://github.com/tollgate-ai/tollgate/compare/v0.20.2...v0.21.0) (2026-11-30)


### Features

* **diagram:** animate several gates and tickets, keep the dot on its lane, and guide motion ([#219](https://github.com/tollgate-ai/tollgate/issues/219)) ([e4cc302](https://github.com/tollgate-ai/tollgate/commit/e4cc30236ae308be7df88b6ec9df1de4fd1e3fc6))

## [0.20.2](https://github.com/tollgate-ai/tollgate/compare/v0.20.1...v0.20.2) (2026-11-30)


### Bug Fixes

* **gate:** judge kept tests from the newest main the try holds, check a try with its own harness change, and fail a review that did not read the whole change ([c6c47e6](https://github.com/tollgate-ai/tollgate/commit/c6c47e6db547f7fbc05ecaa6bd2819a336988f81))

## [0.20.1](https://github.com/tollgate-ai/tollgate/compare/v0.20.0...v0.20.1) (2026-11-30)


### Bug Fixes

* **driver:** route claims on existing tests to an amend, and record a ticket done by a hand merge ([108a5df](https://github.com/tollgate-ai/tollgate/commit/108a5df381fa9d458b7e9fdfd5d94ee424155f7c))

## [0.20.0](https://github.com/tollgate-ai/tollgate/compare/v0.19.1...v0.20.0) (2026-11-30)


### Features

* **core:** add the gate, the driver, the roles, and the lenses ([904e101](https://github.com/tollgate-ai/tollgate/commit/904e101b9028335564fe169a372adeb541ad51aa))

## [0.19.1](https://github.com/tollgate-ai/tollgate/compare/v0.19.0...v0.19.1) (2026-11-30)


### Bug Fixes

* **driver:** end review loops, resume a park, and ask a person past the amend cap ([c97fa6f](https://github.com/tollgate-ai/tollgate/commit/c97fa6fdd9de99b1cb561e7ec4dc16ce2dcffa87))
* **driver:** start from main and skip the merge when main already holds a ready change ([b41ca83](https://github.com/tollgate-ai/tollgate/commit/b41ca830c8d51431ead7f9ba6a78e9d7a33b663a))

## [0.19.0](https://github.com/tollgate-ai/tollgate/compare/v0.18.3...v0.19.0) (2026-11-29)


### Features

* **core:** add the gate, the driver, the roles, and the lenses ([7e8ac51](https://github.com/tollgate-ai/tollgate/commit/7e8ac51be6b29795f01b2587db7b08b5341fb13e))

## [0.18.3](https://github.com/tollgate-ai/tollgate/compare/v0.18.2...v0.18.3) (2026-11-29)


### Bug Fixes

* **gate:** count a try's work from the newest main it merged ([d903ed0](https://github.com/tollgate-ai/tollgate/commit/d903ed0827a6dc8b573465a82af2d3bb6e031ddf))

## [0.18.2](https://github.com/tollgate-ai/tollgate/compare/v0.18.1...v0.18.2) (2026-11-29)


### Bug Fixes

* **gate:** quote the compile errors that name no seam when a locked test did not run ([5e23778](https://github.com/tollgate-ai/tollgate/commit/5e23778c5fa01651fc0d2bd0a68e84f10eb6f74c))
* **gate:** quote the compile errors that name no seam when a locked test did not run ([63743f6](https://github.com/tollgate-ai/tollgate/commit/63743f6dea11c4e6ecc3f1a9f852d86e59b5b72e))

## [0.18.1](https://github.com/tollgate-ai/tollgate/compare/v0.18.0...v0.18.1) (2026-11-29)


### Bug Fixes

* **driver:** merge main into the ticket branch before each try after the first ([d8fa48a](https://github.com/tollgate-ai/tollgate/commit/d8fa48aa6c03b59c222c1e22041ef73f4b915d59))
* **driver:** merge main into the ticket branch before each try after the first ([ee8975d](https://github.com/tollgate-ai/tollgate/commit/ee8975d83a290df18169ccc4f56dded7bd602162))

## [0.18.0](https://github.com/tollgate-ai/tollgate/compare/v0.17.5...v0.18.0) (2026-11-29)


### Features

* **driver:** count a try's time from when its subagent starts ([bd932b3](https://github.com/tollgate-ai/tollgate/commit/bd932b32230c5cf43e5efca9becfa2e7daed589c))
* **gate:** after a merge, lock each test, not the whole file ([8e8c3f4](https://github.com/tollgate-ai/tollgate/commit/8e8c3f48ec54cc3b8d81ae81e0b5e7ce2cd649d7))

## [0.17.5](https://github.com/tollgate-ai/tollgate/compare/v0.17.4...v0.17.5) (2026-11-29)


### Bug Fixes

* **checks:** allow a Go seam call whose return type changes ([988b1d9](https://github.com/tollgate-ai/tollgate/commit/988b1d998f5c9356fafd568a484e7128331915b7))

## [0.17.4](https://github.com/tollgate-ai/tollgate/compare/v0.17.3...v0.17.4) (2026-11-29)


### Bug Fixes

* **gate:** a top-level Go test does not count for a suite method of its name ([a6937b2](https://github.com/tollgate-ai/tollgate/commit/a6937b2fec19f2c7d03e7154bcf99cd7776e3e5e))

## [0.17.3](https://github.com/tollgate-ai/tollgate/compare/v0.17.2...v0.17.3) (2026-11-29)


### Bug Fixes

* **gate:** a passed TestMain does not count a build-tagged Go file as built ([3b0a48d](https://github.com/tollgate-ai/tollgate/commit/3b0a48d57bc2f16fa74cc04fece19784260e99ef))

## [0.17.2](https://github.com/tollgate-ai/tollgate/compare/v0.17.1...v0.17.2) (2026-11-29)


### Bug Fixes

* **driver:** a test check does not refuse the new tests before the freeze ([05372dc](https://github.com/tollgate-ai/tollgate/commit/05372dc3ba7362b590d3a62c3d5270e8817ddee2))

## [0.17.1](https://github.com/tollgate-ai/tollgate/compare/v0.17.0...v0.17.1) (2026-11-28)


### Bug Fixes

* **gate:** count a line as a seam error only when it names a file with a line ([6723497](https://github.com/tollgate-ai/tollgate/commit/6723497b31d06d86e7145d7b6cf0ef31d7144a1e))

## [0.17.0](https://github.com/tollgate-ai/tollgate/compare/v0.16.2...v0.17.0) (2026-11-28)


### Features

* **checks:** run each check that writes a report as a test check, with the variables it names ([#182](https://github.com/tollgate-ai/tollgate/issues/182)) ([813fe8c](https://github.com/tollgate-ai/tollgate/commit/813fe8c46e15f4ec2a82f871e9026052373d371b))
* **diagram:** draw diagrams as SVG, in light and dark ([f7c68e1](https://github.com/tollgate-ai/tollgate/commit/f7c68e1bb2652840c5918e2242319d1527f8d669))
* **driver:** amend a locked ticket when a role shows it is wrong ([#187](https://github.com/tollgate-ai/tollgate/issues/187)) ([32975a0](https://github.com/tollgate-ai/tollgate/commit/32975a0d7ef0eb36f9bf30da53d078436a8beab3))
* **driver:** analyze, plan, and build each ticket until it passes ([9f5c0ae](https://github.com/tollgate-ai/tollgate/commit/9f5c0ae6070b9948aa43b5042b1ea572c945c751))
* **gate:** let a ticket list the tests it adapts to a new signature ([#196](https://github.com/tollgate-ai/tollgate/issues/196)) ([188ea2c](https://github.com/tollgate-ai/tollgate/commit/188ea2c472c8aa4003149eacfe4d7af9c513e60a))
* **gate:** the gate, the store, and the formats it reads ([8766328](https://github.com/tollgate-ai/tollgate/commit/8766328d81d694a19c845205f4e861695b0053cf))
* **hooks:** the guard and the policy of each role ([8901f93](https://github.com/tollgate-ai/tollgate/commit/8901f93bca19580be4980c0b2c257ca9e73ccdc2))
* **roles:** the roles, their prompts, and the review lenses ([fb9a103](https://github.com/tollgate-ai/tollgate/commit/fb9a103419ff963ffb99aaa38dc770c78dbd0b83))
* **session:** hand out review lenses as parallel steps ([#176](https://github.com/tollgate-ai/tollgate/issues/176)) ([27dd5c4](https://github.com/tollgate-ai/tollgate/commit/27dd5c4da8a3b1c00f08513c998113db8d9cfd7c))
* **session:** let several tasks of one project wait at once ([#172](https://github.com/tollgate-ai/tollgate/issues/172)) ([b500961](https://github.com/tollgate-ai/tollgate/commit/b500961730739efb7746889a4eebb53ae66ca914))
* **setup:** set up a project, and run the checks of each git step ([6c1bee0](https://github.com/tollgate-ai/tollgate/commit/6c1bee0b31003e0876cbc9ba8fb4c64b31b0edc4))
* **skills:** the commands you type in Claude Code ([1251c88](https://github.com/tollgate-ai/tollgate/commit/1251c88449dc324c88176146cee06a37fe082b28))


### Bug Fixes

* **analysis:** read a fact with no valid citation as assumed ([#183](https://github.com/tollgate-ai/tollgate/issues/183)) ([3edfb4c](https://github.com/tollgate-ai/tollgate/commit/3edfb4cddda21d607a664ede05efd98ca050db35))
* **checks:** count a member of a seam as a seam name ([#180](https://github.com/tollgate-ai/tollgate/issues/180)) ([dd67774](https://github.com/tollgate-ai/tollgate/commit/dd6777497c6916b60d2c1907bf10f901bb409d74))
* **checks:** count a seam's owner and a generic type's field as seam names ([#177](https://github.com/tollgate-ai/tollgate/issues/177)) ([342dcad](https://github.com/tollgate-ai/tollgate/commit/342dcade053a84269dd497ee1c50b2f51840a1cd))
* **driver:** a ticket waits for its amend and asks no new question ([#188](https://github.com/tollgate-ai/tollgate/issues/188)) ([6505aa9](https://github.com/tollgate-ai/tollgate/commit/6505aa922fee961e29ec1cfdaa1b36b38b320de5))
* **driver:** keep a waiting writer's edits when next runs again ([#190](https://github.com/tollgate-ai/tollgate/issues/190)) ([0e0a3b1](https://github.com/tollgate-ai/tollgate/commit/0e0a3b14534458a1bc80ed9a7454c1b0056251a9))
* **driver:** key each review on the content it judges ([#179](https://github.com/tollgate-ai/tollgate/issues/179)) ([c8e2a15](https://github.com/tollgate-ai/tollgate/commit/c8e2a153b0463834981bd1462d229c7d3491b382))
* **driver:** replay the plan's writing in session mode so review stops at four rounds ([#164](https://github.com/tollgate-ai/tollgate/issues/164)) ([d3d815e](https://github.com/tollgate-ai/tollgate/commit/d3d815e28aad48dd9118e494c68484e02880fe52))
* **driver:** review only the change in plan review rounds after the first ([#184](https://github.com/tollgate-ai/tollgate/issues/184)) ([cd46989](https://github.com/tollgate-ai/tollgate/commit/cd46989681df450705f6a950cf4efd68ce1e732a))
* **driver:** route each problem to the role that can fix it ([#169](https://github.com/tollgate-ai/tollgate/issues/169)) ([3c34cfa](https://github.com/tollgate-ai/tollgate/commit/3c34cfa0c03ea91f609f78085d2a1492a10e26a0))
* **gate:** count a Go file as not built when only another check built its package ([#200](https://github.com/tollgate-ai/tollgate/issues/200)) ([e9efd5c](https://github.com/tollgate-ai/tollgate/commit/e9efd5c23e6ddd8c7051d8a2187ecb8e0dc64340))
* **gate:** lock Go tests in mixed files and on changed seam signatures ([#194](https://github.com/tollgate-ai/tollgate/issues/194)) ([6eb8bf5](https://github.com/tollgate-ai/tollgate/commit/6eb8bf54a89068d1b8474fc69b2842a58fc23760))
* **gate:** read go test seam errors, suite scores, double maps and amend replays ([#198](https://github.com/tollgate-ai/tollgate/issues/198)) ([8078135](https://github.com/tollgate-ai/tollgate/commit/807813573f05f13493968cdbad7b072a4a144633))
* **guard:** let a role run commands in its own copy while several steps wait ([#174](https://github.com/tollgate-ai/tollgate/issues/174)) ([27a626a](https://github.com/tollgate-ai/tollgate/commit/27a626a7de96c57dc48f59c77e3496775d560203))
* **session:** keep the events a replay holds when it never reaches its step ([#166](https://github.com/tollgate-ai/tollgate/issues/166)) ([0683ffe](https://github.com/tollgate-ai/tollgate/commit/0683ffef85c1abb522e7c1022e62fedf5bced6b4))
* **task:** write and review a plan sent back before a new decision ([#168](https://github.com/tollgate-ai/tollgate/issues/168)) ([537390e](https://github.com/tollgate-ai/tollgate/commit/537390ea420264bfb4c7b142a8239690cb419859))

## [0.16.2](https://github.com/tollgate-ai/tollgate/compare/v0.16.1...v0.16.2) (2026-11-28)


### Bug Fixes

* **gate:** count a Go file as not built when only another check built its package ([#200](https://github.com/tollgate-ai/tollgate/issues/200)) ([e9efd5c](https://github.com/tollgate-ai/tollgate/commit/e9efd5c23e6ddd8c7051d8a2187ecb8e0dc64340))

## [0.16.1](https://github.com/tollgate-ai/tollgate/compare/v0.16.0...v0.16.1) (2026-11-28)


### Bug Fixes

* **gate:** read go test seam errors, suite scores, double maps and amend replays ([#198](https://github.com/tollgate-ai/tollgate/issues/198)) ([8078135](https://github.com/tollgate-ai/tollgate/commit/807813573f05f13493968cdbad7b072a4a144633))

## [0.16.0](https://github.com/tollgate-ai/tollgate/compare/v0.15.3...v0.16.0) (2026-11-28)


### Features

* **gate:** let a ticket list the tests it adapts to a new signature ([#196](https://github.com/tollgate-ai/tollgate/issues/196)) ([188ea2c](https://github.com/tollgate-ai/tollgate/commit/188ea2c472c8aa4003149eacfe4d7af9c513e60a))

## [0.15.3](https://github.com/tollgate-ai/tollgate/compare/v0.15.2...v0.15.3) (2026-11-28)


### Bug Fixes

* **gate:** lock Go tests in mixed files and on changed seam signatures ([#194](https://github.com/tollgate-ai/tollgate/issues/194)) ([6eb8bf5](https://github.com/tollgate-ai/tollgate/commit/6eb8bf54a89068d1b8474fc69b2842a58fc23760))

## [0.15.2](https://github.com/tollgate-ai/tollgate/compare/v0.15.1...v0.15.2) (2026-11-28)


### Bug Fixes

* **driver:** keep a waiting writer's edits when next runs again ([#190](https://github.com/tollgate-ai/tollgate/issues/190)) ([0e0a3b1](https://github.com/tollgate-ai/tollgate/commit/0e0a3b14534458a1bc80ed9a7454c1b0056251a9))

## [0.15.1](https://github.com/tollgate-ai/tollgate/compare/v0.15.0...v0.15.1) (2026-11-28)


### Bug Fixes

* **driver:** a ticket waits for its amend and asks no new question ([#188](https://github.com/tollgate-ai/tollgate/issues/188)) ([6505aa9](https://github.com/tollgate-ai/tollgate/commit/6505aa922fee961e29ec1cfdaa1b36b38b320de5))

## [0.15.0](https://github.com/tollgate-ai/tollgate/compare/v0.14.3...v0.15.0) (2026-11-28)


### Features

* **checks:** run each check that writes a report as a test check, with the variables it names ([#182](https://github.com/tollgate-ai/tollgate/issues/182)) ([813fe8c](https://github.com/tollgate-ai/tollgate/commit/813fe8c46e15f4ec2a82f871e9026052373d371b))
* **driver:** amend a locked ticket when a role shows it is wrong ([#187](https://github.com/tollgate-ai/tollgate/issues/187)) ([32975a0](https://github.com/tollgate-ai/tollgate/commit/32975a0d7ef0eb36f9bf30da53d078436a8beab3))


### Bug Fixes

* **analysis:** read a fact with no valid citation as assumed ([#183](https://github.com/tollgate-ai/tollgate/issues/183)) ([3edfb4c](https://github.com/tollgate-ai/tollgate/commit/3edfb4cddda21d607a664ede05efd98ca050db35))
* **driver:** review only the change in plan review rounds after the first ([#184](https://github.com/tollgate-ai/tollgate/issues/184)) ([cd46989](https://github.com/tollgate-ai/tollgate/commit/cd46989681df450705f6a950cf4efd68ce1e732a))

## [0.14.3](https://github.com/tollgate-ai/tollgate/compare/v0.14.2...v0.14.3) (2026-11-28)


### Bug Fixes

* **checks:** count a member of a seam as a seam name ([#180](https://github.com/tollgate-ai/tollgate/issues/180)) ([dd67774](https://github.com/tollgate-ai/tollgate/commit/dd6777497c6916b60d2c1907bf10f901bb409d74))
* **driver:** key each review on the content it judges ([#179](https://github.com/tollgate-ai/tollgate/issues/179)) ([c8e2a15](https://github.com/tollgate-ai/tollgate/commit/c8e2a153b0463834981bd1462d229c7d3491b382))

## [0.14.2](https://github.com/tollgate-ai/tollgate/compare/v0.14.1...v0.14.2) (2026-11-28)


### Bug Fixes

* **checks:** count a seam's owner and a generic type's field as seam names ([#177](https://github.com/tollgate-ai/tollgate/issues/177)) ([342dcad](https://github.com/tollgate-ai/tollgate/commit/342dcade053a84269dd497ee1c50b2f51840a1cd))

## [0.14.1](https://github.com/tollgate-ai/tollgate/compare/v0.14.0...v0.14.1) (2026-11-28)


### Bug Fixes

* **guard:** let a role run commands in its own copy while several steps wait ([#174](https://github.com/tollgate-ai/tollgate/issues/174)) ([27a626a](https://github.com/tollgate-ai/tollgate/commit/27a626a7de96c57dc48f59c77e3496775d560203))

## [0.14.0](https://github.com/tollgate-ai/tollgate/compare/v0.13.3...v0.14.0) (2026-11-28)


### Features

* **session:** let several tasks of one project wait at once ([#172](https://github.com/tollgate-ai/tollgate/issues/172)) ([b500961](https://github.com/tollgate-ai/tollgate/commit/b500961730739efb7746889a4eebb53ae66ca914))

## [0.13.3](https://github.com/tollgate-ai/tollgate/compare/v0.13.2...v0.13.3) (2026-11-28)


### Bug Fixes

* **driver:** route each problem to the role that can fix it ([#169](https://github.com/tollgate-ai/tollgate/issues/169)) ([3c34cfa](https://github.com/tollgate-ai/tollgate/commit/3c34cfa0c03ea91f609f78085d2a1492a10e26a0))

## [0.13.2](https://github.com/tollgate-ai/tollgate/compare/v0.13.1...v0.13.2) (2026-11-27)


### Bug Fixes

* **session:** keep the events a replay holds when it never reaches its step ([#166](https://github.com/tollgate-ai/tollgate/issues/166)) ([0683ffe](https://github.com/tollgate-ai/tollgate/commit/0683ffef85c1abb522e7c1022e62fedf5bced6b4))
* **task:** write and review a plan sent back before a new decision ([#168](https://github.com/tollgate-ai/tollgate/issues/168)) ([537390e](https://github.com/tollgate-ai/tollgate/commit/537390ea420264bfb4c7b142a8239690cb419859))

## [0.13.1](https://github.com/tollgate-ai/tollgate/compare/v0.13.0...v0.13.1) (2026-11-27)


### Bug Fixes

* **driver:** replay the plan's writing in session mode so review stops at four rounds ([#164](https://github.com/tollgate-ai/tollgate/issues/164)) ([d3d815e](https://github.com/tollgate-ai/tollgate/commit/d3d815e28aad48dd9118e494c68484e02880fe52))

## [0.13.0](https://github.com/tollgate-ai/tollgate/compare/v0.12.1...v0.13.0) (2026-11-27)


### Features

* **diagram:** draw diagrams as SVG, in light and dark ([f7c68e1](https://github.com/tollgate-ai/tollgate/commit/f7c68e1bb2652840c5918e2242319d1527f8d669))
* **driver:** analyze, plan, and build each ticket until it passes ([9f5c0ae](https://github.com/tollgate-ai/tollgate/commit/9f5c0ae6070b9948aa43b5042b1ea572c945c751))
* **gate:** the gate, the store, and the formats it reads ([8766328](https://github.com/tollgate-ai/tollgate/commit/8766328d81d694a19c845205f4e861695b0053cf))
* **hooks:** the guard and the policy of each role ([8901f93](https://github.com/tollgate-ai/tollgate/commit/8901f93bca19580be4980c0b2c257ca9e73ccdc2))
* **roles:** the roles, their prompts, and the review lenses ([fb9a103](https://github.com/tollgate-ai/tollgate/commit/fb9a103419ff963ffb99aaa38dc770c78dbd0b83))
* **setup:** set up a project, and run the checks of each git step ([6c1bee0](https://github.com/tollgate-ai/tollgate/commit/6c1bee0b31003e0876cbc9ba8fb4c64b31b0edc4))
* **skills:** the commands you type in Claude Code ([1251c88](https://github.com/tollgate-ai/tollgate/commit/1251c88449dc324c88176146cee06a37fe082b28))

## [0.12.1](https://github.com/tollgate-ai/tollgate/compare/v0.12.0...v0.12.1) (2026-11-27)


### Bug Fixes

* **checks:** skip the Go "too many errors" line in a seam error ([6ea196e](https://github.com/tollgate-ai/tollgate/commit/6ea196e60afba661e483c2e03ffa50221d530379))
* **checks:** skip the golangci-lint package header in a seam error ([3abb338](https://github.com/tollgate-ai/tollgate/commit/3abb3389b537acd9241da653b4c7636463c2b61e))
* **driver:** let a locked test name a seam that is not built yet ([9239806](https://github.com/tollgate-ai/tollgate/commit/9239806205271caea9d0c50f916279eb09bc80ac))
* **freeze:** lock Go tests whose package needs a seam to compile ([4b8faff](https://github.com/tollgate-ai/tollgate/commit/4b8fafff944c298722c35108163e9cbe0c236ec4))
* **freeze:** read a Go build failure from the output line too ([8525c13](https://github.com/tollgate-ai/tollgate/commit/8525c13ffa20e9c4c07a0a99bfea7af58bf57237))

## [0.12.0](https://github.com/tollgate-ai/tollgate/compare/v0.11.2...v0.12.0) (2026-11-26)


### ⚠ BREAKING CHANGES

* **gate:** add the spec setting, and remove signers and owners ([#130](https://github.com/tollgate-ai/tollgate/issues/130))
* **tickets:** ask each ticket for the kinds of test it needs ([#121](https://github.com/tollgate-ai/tollgate/issues/121))
* **driver:** run Tollgate's roles as subagents in your own session ([#115](https://github.com/tollgate-ai/tollgate/issues/115))

### Features

* **agents:** ship each role as a Claude Code subagent ([#111](https://github.com/tollgate-ai/tollgate/issues/111)) ([4728621](https://github.com/tollgate-ai/tollgate/commit/4728621a80a27fe8c5fd2efe31e8dfc59b9000b9))
* **brainstorm:** turn a rough idea into a brief ([#128](https://github.com/tollgate-ai/tollgate/issues/128)) ([5f1a844](https://github.com/tollgate-ai/tollgate/commit/5f1a8448f1fc4a35adbbd087e7b2156d957af1e5))
* **diagram:** draw C4, use case, class, and ER diagrams, and a C4 context as a scene ([#122](https://github.com/tollgate-ai/tollgate/issues/122)) ([31313e1](https://github.com/tollgate-ai/tollgate/commit/31313e19b75f95265bc3e8ae49c12d3af6ce4470))
* **diagram:** draw diagrams as SVG, in light and dark ([b3b5d0f](https://github.com/tollgate-ai/tollgate/commit/b3b5d0f72d590a2acd50908375a382fc5d2e74a5))
* **diagram:** draw UML sequence diagrams and state machines ([#109](https://github.com/tollgate-ai/tollgate/issues/109)) ([ad9722b](https://github.com/tollgate-ai/tollgate/commit/ad9722b1aa559fdd9e4774d7eda7d64d0f824e2a))
* **diagram:** moving dots on every arrow, and one Tollgate hook run from setup/ ([#150](https://github.com/tollgate-ai/tollgate/issues/150)) ([088b120](https://github.com/tollgate-ai/tollgate/commit/088b1203559aace06a093d1c9783695c2ce2317c))
* **docs:** add the decision record step, and close gaps in the spec rules ([#132](https://github.com/tollgate-ai/tollgate/issues/132)) ([176cd00](https://github.com/tollgate-ai/tollgate/commit/176cd004a4f7b8a989a3d1af2b8de7fefb7feea8))
* **docs:** make a task write what it adds into the spec docs ([#135](https://github.com/tollgate-ai/tollgate/issues/135)) ([cc1c2c9](https://github.com/tollgate-ai/tollgate/commit/cc1c2c9560530ff50446d9a58c4fbe0860ccacba))
* **driver:** analyze, plan, and build each ticket until it passes ([6d95ad0](https://github.com/tollgate-ai/tollgate/commit/6d95ad0fb33de727f64e34499e41ba86bcb55b6d))
* **driver:** run Tollgate's roles as subagents in your own session ([#115](https://github.com/tollgate-ai/tollgate/issues/115)) ([db50916](https://github.com/tollgate-ai/tollgate/commit/db50916f88751370a26dbe28ea618a1587af8c1e))
* **driver:** the builder writes a diagram's spec, and Tollgate draws it ([#98](https://github.com/tollgate-ai/tollgate/issues/98)) ([3a5ea13](https://github.com/tollgate-ai/tollgate/commit/3a5ea133454b0ecf56c3afd65d98292c3adc4815))
* **gate:** add the spec setting, and remove signers and owners ([#130](https://github.com/tollgate-ai/tollgate/issues/130)) ([bda3ac5](https://github.com/tollgate-ai/tollgate/commit/bda3ac5abf9fe7e78b31ea1e14d1083b8bde8684))
* **gate:** the gate, the store, and the formats it reads ([d7a0ec9](https://github.com/tollgate-ai/tollgate/commit/d7a0ec92888de7f2c1a55475c7e02a66e1f9af06))
* **hooks:** apply each role's rules by agent type, and let your session push a branch ([#113](https://github.com/tollgate-ai/tollgate/issues/113)) ([72a6148](https://github.com/tollgate-ai/tollgate/commit/72a614848a6741942b6b26fdc97e6b1c0e4654a1))
* **hooks:** the guard and the policy of each role ([d37a9b5](https://github.com/tollgate-ai/tollgate/commit/d37a9b5f0a4a862b63b413372afcde4511744dc1))
* **init:** run the project's checks side by side before a push ([#144](https://github.com/tollgate-ai/tollgate/issues/144)) ([5f26250](https://github.com/tollgate-ai/tollgate/commit/5f26250019200c97ffa7215d1c6108d548057201))
* **settings:** run background roles in Docker's Claude Code image by default ([#118](https://github.com/tollgate-ai/tollgate/issues/118)) ([86d96cf](https://github.com/tollgate-ai/tollgate/commit/86d96cfc3c0d48334bc05a1b0acb09d2c26b4a67))
* **setup:** check the words drawn in a diagram against the word list ([#124](https://github.com/tollgate-ai/tollgate/issues/124)) ([556a87b](https://github.com/tollgate-ai/tollgate/commit/556a87b10a33d4fcf6d83f6b94d38309d9211749))
* **setup:** set up a project, and check each commit with pre-commit ([16a6b07](https://github.com/tollgate-ai/tollgate/commit/16a6b0755fcdf1e81012fb266e0126d6d3b74d0f))
* **setup:** the project's checks are hooks of its own pre-commit config ([#152](https://github.com/tollgate-ai/tollgate/issues/152)) ([9c746af](https://github.com/tollgate-ai/tollgate/commit/9c746af488f10212aa666445f5c558a177219e6a))
* **skills:** the commands you type in Claude Code ([a8d32b2](https://github.com/tollgate-ai/tollgate/commit/a8d32b2db613b09bd72e4312a2848f66bbcf40c1))
* **tickets:** ask each ticket for the kinds of test it needs ([#121](https://github.com/tollgate-ai/tollgate/issues/121)) ([bddd463](https://github.com/tollgate-ai/tollgate/commit/bddd463fdd17766cfac78dc58980c7bcc15cdce9))


### Bug Fixes

* **analysis:** let a fact about a missing item cite its folder, and say how to fix a refused analysis ([#139](https://github.com/tollgate-ai/tollgate/issues/139)) ([7319177](https://github.com/tollgate-ai/tollgate/commit/73191773cb6a163b91a2d5717f2a491769aea1dc))
* **checks:** stop the local git settings from changing the checks and the tests ([#133](https://github.com/tollgate-ai/tollgate/issues/133)) ([8136b0f](https://github.com/tollgate-ai/tollgate/commit/8136b0f5e94c8553e0703bb97f4641790a688550))
* **diagram:** draw pre-commit as its own object, and keep one meaning for each object ([#127](https://github.com/tollgate-ai/tollgate/issues/127)) ([e9a87e9](https://github.com/tollgate-ai/tollgate/commit/e9a87e9f471048041384e899c823939628e3d432))
* **diagram:** pin each label to the center of its part ([#97](https://github.com/tollgate-ai/tollgate/issues/97)) ([b28372a](https://github.com/tollgate-ai/tollgate/commit/b28372a53192c9a73925b1c735f92dea9012b14a))
* **driver:** never let two drivers hold one run lock ([#120](https://github.com/tollgate-ai/tollgate/issues/120)) ([479642d](https://github.com/tollgate-ai/tollgate/commit/479642daa6f532c33f22de940f08b59cc6789799))
* **gate:** read citations and checklist marks without slow backtracking ([#101](https://github.com/tollgate-ai/tollgate/issues/101)) ([f240334](https://github.com/tollgate-ai/tollgate/commit/f240334c8668b64557f19de27684dc4f55381648))
* **init:** run the hook checks with uv ([#143](https://github.com/tollgate-ai/tollgate/issues/143)) ([442ea27](https://github.com/tollgate-ai/tollgate/commit/442ea279c77ebc4d1da7a89e0d96d6b829b1805f))
* **init:** run Tollgate's checks from one script, and keep the project's checks as plain hooks ([425af0b](https://github.com/tollgate-ai/tollgate/commit/425af0ba3548dc9fbd284bbb1a08fc45157295e7))
* **init:** set up Tollgate's own project, which runs its checks from setup/ ([#154](https://github.com/tollgate-ai/tollgate/issues/154)) ([2f5b377](https://github.com/tollgate-ai/tollgate/commit/2f5b377891c197fcd4c3b10231bffe60e40e6c1b))
* **init:** write the settings from a draft file, so the guard stays closed ([#137](https://github.com/tollgate-ai/tollgate/issues/137)) ([db81be9](https://github.com/tollgate-ai/tollgate/commit/db81be93bd750a0dab90b7b2ba707f3a497ab2d8))
* **plan:** send a plan that breaks a rule back to the planner, not stop the task ([#141](https://github.com/tollgate-ai/tollgate/issues/141)) ([0f02602](https://github.com/tollgate-ai/tollgate/commit/0f02602a323b2dd3bfc52d6c9b726bf89c2310f3))
* **session:** log each event once on a replay, and let existing tests cover a kept behavior ([#125](https://github.com/tollgate-ai/tollgate/issues/125)) ([edbeb06](https://github.com/tollgate-ai/tollgate/commit/edbeb06a29ec65e4c7c3ffe3d2a04bd4f78aa7bf))
* **setup:** skip CHANGELOG.md in the writing check ([#108](https://github.com/tollgate-ai/tollgate/issues/108)) ([b0e0cbb](https://github.com/tollgate-ai/tollgate/commit/b0e0cbb0f95a388046404f51a02217500643ea3b))
* **setup:** skip pip requirements files in the writing check ([#104](https://github.com/tollgate-ai/tollgate/issues/104)) ([e9a17a2](https://github.com/tollgate-ai/tollgate/commit/e9a17a2ce35285317c6db18ac891e7821457360d))
* **setup:** stop a home from showing a change each time a project moves on ([#114](https://github.com/tollgate-ai/tollgate/issues/114)) ([970a3d3](https://github.com/tollgate-ai/tollgate/commit/970a3d34c0681e3978627a118e56da998a4d337a))
* **skills:** run the plugin's Python code, not a project package of the same name ([#107](https://github.com/tollgate-ai/tollgate/issues/107)) ([0207f33](https://github.com/tollgate-ai/tollgate/commit/0207f33823f0c39eba08c286e244642b711f0fbe))
* **task:** run a roadmap in session mode, the same as a task ([#157](https://github.com/tollgate-ai/tollgate/issues/157)) ([f709c3d](https://github.com/tollgate-ai/tollgate/commit/f709c3d04ff54a8579f55d81283bfd14d24bdcd9))
* **task:** send back a plan that leaves the required README missing, and replay it ([#126](https://github.com/tollgate-ai/tollgate/issues/126)) ([8f6d87a](https://github.com/tollgate-ai/tollgate/commit/8f6d87a6741110d37483c684f101ffb20a522bc5))
* **tests:** start the tests without the git location variables ([#147](https://github.com/tollgate-ai/tollgate/issues/147)) ([8e15561](https://github.com/tollgate-ai/tollgate/commit/8e1556105f400bccfa6f1fe7759c31285e4f54ea))

## [0.11.2](https://github.com/tollgate-ai/tollgate/compare/v0.11.1...v0.11.2) (2026-11-26)


### Bug Fixes

* **task:** run a roadmap in session mode, the same as a task ([#157](https://github.com/tollgate-ai/tollgate/issues/157)) ([f709c3d](https://github.com/tollgate-ai/tollgate/commit/f709c3d04ff54a8579f55d81283bfd14d24bdcd9))

## [0.11.1](https://github.com/tollgate-ai/tollgate/compare/v0.11.0...v0.11.1) (2026-11-26)


### Bug Fixes

* **init:** set up Tollgate's own project, which runs its checks from setup/ ([#154](https://github.com/tollgate-ai/tollgate/issues/154)) ([2f5b377](https://github.com/tollgate-ai/tollgate/commit/2f5b377891c197fcd4c3b10231bffe60e40e6c1b))

## [0.11.0](https://github.com/tollgate-ai/tollgate/compare/v0.10.0...v0.11.0) (2026-11-26)


### Features

* **setup:** the project's checks are hooks of its own pre-commit config ([#152](https://github.com/tollgate-ai/tollgate/issues/152)) ([9c746af](https://github.com/tollgate-ai/tollgate/commit/9c746af488f10212aa666445f5c558a177219e6a))

## [0.10.0](https://github.com/tollgate-ai/tollgate/compare/v0.9.2...v0.10.0) (2026-11-25)


### Features

* **diagram:** moving dots on every arrow, and one Tollgate hook run from setup/ ([#150](https://github.com/tollgate-ai/tollgate/issues/150)) ([088b120](https://github.com/tollgate-ai/tollgate/commit/088b1203559aace06a093d1c9783695c2ce2317c))

## [0.9.2](https://github.com/tollgate-ai/tollgate/compare/v0.9.1...v0.9.2) (2026-11-25)


### Bug Fixes

* **tests:** start the tests without the git location variables ([#147](https://github.com/tollgate-ai/tollgate/issues/147)) ([8e15561](https://github.com/tollgate-ai/tollgate/commit/8e1556105f400bccfa6f1fe7759c31285e4f54ea))

## [0.9.1](https://github.com/tollgate-ai/tollgate/compare/v0.9.0...v0.9.1) (2026-11-25)


### Bug Fixes

* **init:** run Tollgate's checks from one script, and keep the project's checks as plain hooks ([425af0b](https://github.com/tollgate-ai/tollgate/commit/425af0ba3548dc9fbd284bbb1a08fc45157295e7))

## [0.9.0](https://github.com/tollgate-ai/tollgate/compare/v0.8.2...v0.9.0) (2026-11-25)


### Features

* **init:** run the project's checks side by side before a push ([#144](https://github.com/tollgate-ai/tollgate/issues/144)) ([5f26250](https://github.com/tollgate-ai/tollgate/commit/5f26250019200c97ffa7215d1c6108d548057201))


### Bug Fixes

* **init:** run the hook checks with uv ([#143](https://github.com/tollgate-ai/tollgate/issues/143)) ([442ea27](https://github.com/tollgate-ai/tollgate/commit/442ea279c77ebc4d1da7a89e0d96d6b829b1805f))
* **plan:** send a plan that breaks a rule back to the planner, not stop the task ([#141](https://github.com/tollgate-ai/tollgate/issues/141)) ([0f02602](https://github.com/tollgate-ai/tollgate/commit/0f02602a323b2dd3bfc52d6c9b726bf89c2310f3))

## [0.8.2](https://github.com/tollgate-ai/tollgate/compare/v0.8.1...v0.8.2) (2026-11-25)


### Bug Fixes

* **analysis:** let a fact about a missing item cite its folder, and say how to fix a refused analysis ([#139](https://github.com/tollgate-ai/tollgate/issues/139)) ([7319177](https://github.com/tollgate-ai/tollgate/commit/73191773cb6a163b91a2d5717f2a491769aea1dc))

## [0.8.1](https://github.com/tollgate-ai/tollgate/compare/v0.8.0...v0.8.1) (2026-11-25)


### Bug Fixes

* **init:** write the settings from a draft file, so the guard stays closed ([#137](https://github.com/tollgate-ai/tollgate/issues/137)) ([db81be9](https://github.com/tollgate-ai/tollgate/commit/db81be93bd750a0dab90b7b2ba707f3a497ab2d8))

## [0.8.0](https://github.com/tollgate-ai/tollgate/compare/v0.7.0...v0.8.0) (2026-11-25)


### Features

* **docs:** make a task write what it adds into the spec docs ([#135](https://github.com/tollgate-ai/tollgate/issues/135)) ([cc1c2c9](https://github.com/tollgate-ai/tollgate/commit/cc1c2c9560530ff50446d9a58c4fbe0860ccacba))

## [0.7.0](https://github.com/tollgate-ai/tollgate/compare/v0.6.0...v0.7.0) (2026-11-24)


### ⚠ BREAKING CHANGES

* **gate:** add the spec setting, and remove signers and owners ([#130](https://github.com/tollgate-ai/tollgate/issues/130))

### Features

* **docs:** add the decision record step, and close gaps in the spec rules ([#132](https://github.com/tollgate-ai/tollgate/issues/132)) ([176cd00](https://github.com/tollgate-ai/tollgate/commit/176cd004a4f7b8a989a3d1af2b8de7fefb7feea8))
* **gate:** add the spec setting, and remove signers and owners ([#130](https://github.com/tollgate-ai/tollgate/issues/130)) ([bda3ac5](https://github.com/tollgate-ai/tollgate/commit/bda3ac5abf9fe7e78b31ea1e14d1083b8bde8684))


### Bug Fixes

* **checks:** stop the local git settings from changing the checks and the tests ([#133](https://github.com/tollgate-ai/tollgate/issues/133)) ([8136b0f](https://github.com/tollgate-ai/tollgate/commit/8136b0f5e94c8553e0703bb97f4641790a688550))

## [0.6.0](https://github.com/tollgate-ai/tollgate/compare/v0.5.0...v0.6.0) (2026-11-23)


### Features

* **brainstorm:** turn a rough idea into a brief ([#128](https://github.com/tollgate-ai/tollgate/issues/128)) ([5f1a844](https://github.com/tollgate-ai/tollgate/commit/5f1a8448f1fc4a35adbbd087e7b2156d957af1e5))


### Bug Fixes

* **diagram:** draw pre-commit as its own object, and keep one meaning for each object ([#127](https://github.com/tollgate-ai/tollgate/issues/127)) ([e9a87e9](https://github.com/tollgate-ai/tollgate/commit/e9a87e9f471048041384e899c823939628e3d432))
* **task:** send back a plan that leaves the required README missing, and replay it ([#126](https://github.com/tollgate-ai/tollgate/issues/126)) ([8f6d87a](https://github.com/tollgate-ai/tollgate/commit/8f6d87a6741110d37483c684f101ffb20a522bc5))

## [0.5.0](https://github.com/tollgate-ai/tollgate/compare/v0.4.0...v0.5.0) (2026-11-23)


### Features

* **diagram:** draw C4, use case, class, and ER diagrams, and a C4 context as a scene ([#122](https://github.com/tollgate-ai/tollgate/issues/122)) ([31313e1](https://github.com/tollgate-ai/tollgate/commit/31313e19b75f95265bc3e8ae49c12d3af6ce4470))
* **setup:** check the words drawn in a diagram against the word list ([#124](https://github.com/tollgate-ai/tollgate/issues/124)) ([556a87b](https://github.com/tollgate-ai/tollgate/commit/556a87b10a33d4fcf6d83f6b94d38309d9211749))


### Bug Fixes

* **session:** log each event once on a replay, and let existing tests cover a kept behavior ([#125](https://github.com/tollgate-ai/tollgate/issues/125)) ([edbeb06](https://github.com/tollgate-ai/tollgate/commit/edbeb06a29ec65e4c7c3ffe3d2a04bd4f78aa7bf))

## [0.4.0](https://github.com/tollgate-ai/tollgate/compare/v0.3.0...v0.4.0) (2026-11-23)


### ⚠ BREAKING CHANGES

* **tickets:** ask each ticket for the kinds of test it needs ([#121](https://github.com/tollgate-ai/tollgate/issues/121))

### Features

* **settings:** run background roles in Docker's Claude Code image by default ([#118](https://github.com/tollgate-ai/tollgate/issues/118)) ([86d96cf](https://github.com/tollgate-ai/tollgate/commit/86d96cfc3c0d48334bc05a1b0acb09d2c26b4a67))
* **tickets:** ask each ticket for the kinds of test it needs ([#121](https://github.com/tollgate-ai/tollgate/issues/121)) ([bddd463](https://github.com/tollgate-ai/tollgate/commit/bddd463fdd17766cfac78dc58980c7bcc15cdce9))


### Bug Fixes

* **driver:** never let two drivers hold one run lock ([#120](https://github.com/tollgate-ai/tollgate/issues/120)) ([479642d](https://github.com/tollgate-ai/tollgate/commit/479642daa6f532c33f22de940f08b59cc6789799))

## [0.3.0](https://github.com/tollgate-ai/tollgate/compare/v0.2.0...v0.3.0) (2026-11-22)


### ⚠ BREAKING CHANGES

* **driver:** run Tollgate's roles as subagents in your own session ([#115](https://github.com/tollgate-ai/tollgate/issues/115))

### Features

* **agents:** ship each role as a Claude Code subagent ([#111](https://github.com/tollgate-ai/tollgate/issues/111)) ([4728621](https://github.com/tollgate-ai/tollgate/commit/4728621a80a27fe8c5fd2efe31e8dfc59b9000b9))
* **driver:** run Tollgate's roles as subagents in your own session ([#115](https://github.com/tollgate-ai/tollgate/issues/115)) ([db50916](https://github.com/tollgate-ai/tollgate/commit/db50916f88751370a26dbe28ea618a1587af8c1e))
* **hooks:** apply each role's rules by agent type, and let your session push a branch ([#113](https://github.com/tollgate-ai/tollgate/issues/113)) ([72a6148](https://github.com/tollgate-ai/tollgate/commit/72a614848a6741942b6b26fdc97e6b1c0e4654a1))


### Bug Fixes

* **setup:** stop a home from showing a change each time a project moves on ([#114](https://github.com/tollgate-ai/tollgate/issues/114)) ([970a3d3](https://github.com/tollgate-ai/tollgate/commit/970a3d34c0681e3978627a118e56da998a4d337a))

## [0.2.0](https://github.com/tollgate-ai/tollgate/compare/v0.1.1...v0.2.0) (2026-11-22)


### Features

* **diagram:** draw UML sequence diagrams and state machines ([#109](https://github.com/tollgate-ai/tollgate/issues/109)) ([ad9722b](https://github.com/tollgate-ai/tollgate/commit/ad9722b1aa559fdd9e4774d7eda7d64d0f824e2a))

## [0.1.1](https://github.com/tollgate-ai/tollgate/compare/v0.1.0...v0.1.1) (2026-11-22)


### Bug Fixes

* **setup:** skip CHANGELOG.md in the writing check ([#108](https://github.com/tollgate-ai/tollgate/issues/108)) ([b0e0cbb](https://github.com/tollgate-ai/tollgate/commit/b0e0cbb0f95a388046404f51a02217500643ea3b))
* **setup:** skip pip requirements files in the writing check ([#104](https://github.com/tollgate-ai/tollgate/issues/104)) ([e9a17a2](https://github.com/tollgate-ai/tollgate/commit/e9a17a2ce35285317c6db18ac891e7821457360d))
* **skills:** run the plugin's Python code, not a project package of the same name ([#107](https://github.com/tollgate-ai/tollgate/issues/107)) ([0207f33](https://github.com/tollgate-ai/tollgate/commit/0207f33823f0c39eba08c286e244642b711f0fbe))

## 0.1.0 (2026-11-22)


### Features

* **diagram:** draw diagrams as SVG, in light and dark ([b3b5d0f](https://github.com/tollgate-ai/tollgate/commit/b3b5d0f72d590a2acd50908375a382fc5d2e74a5))
* **driver:** analyze, plan, and build each ticket until it passes ([6d95ad0](https://github.com/tollgate-ai/tollgate/commit/6d95ad0fb33de727f64e34499e41ba86bcb55b6d))
* **driver:** the builder writes a diagram's spec, and Tollgate draws it ([#98](https://github.com/tollgate-ai/tollgate/issues/98)) ([3a5ea13](https://github.com/tollgate-ai/tollgate/commit/3a5ea133454b0ecf56c3afd65d98292c3adc4815))
* **gate:** the gate, the store, and the formats it reads ([d7a0ec9](https://github.com/tollgate-ai/tollgate/commit/d7a0ec92888de7f2c1a55475c7e02a66e1f9af06))
* **hooks:** the guard and the policy of each role ([d37a9b5](https://github.com/tollgate-ai/tollgate/commit/d37a9b5f0a4a862b63b413372afcde4511744dc1))
* **setup:** set up a project, and check each commit with pre-commit ([16a6b07](https://github.com/tollgate-ai/tollgate/commit/16a6b0755fcdf1e81012fb266e0126d6d3b74d0f))
* **skills:** the commands you type in Claude Code ([a8d32b2](https://github.com/tollgate-ai/tollgate/commit/a8d32b2db613b09bd72e4312a2848f66bbcf40c1))


### Bug Fixes

* **diagram:** pin each label to the center of its part ([#97](https://github.com/tollgate-ai/tollgate/issues/97)) ([b28372a](https://github.com/tollgate-ai/tollgate/commit/b28372a53192c9a73925b1c735f92dea9012b14a))
* **gate:** read citations and checklist marks without slow backtracking ([#101](https://github.com/tollgate-ai/tollgate/issues/101)) ([f240334](https://github.com/tollgate-ai/tollgate/commit/f240334c8668b64557f19de27684dc4f55381648))
