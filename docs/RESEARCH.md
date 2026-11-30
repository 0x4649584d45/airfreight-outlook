# 货代管理层如何判断中美空运市场

研究截点：2026-11-10，上海。把观察期、发布日期、方向和运价口径都带进决策。对有包量承诺的航线负责人，重要的是淡旺转换、额外买舱的成本以及承诺卖价所跨的期限。无需上传合同、客户名单、票重或买价。

**先定标尺。** 第一份可到期验真的判断采用 WorldACD 的中国→美国月均价，基准是同一发布方的 10 月值。机场级首选浦东→美国、香港→美国两条分开的序列；[Baltic 航空指数目录](https://www.balticexchange.com/en/data-services/market-information0/air-freight-services.html)和[方法手册](https://www.balticexchange.com/content/dam/balticexchange/consumer/documents/Baltic%20Air%20Freight%20Guide%20v1.5%20.pdf)可定位 BAI84 与 BAI34（一般货物的综合报价口径）。两条线的指数本身不等于全部即期成交，浦东出港综合指数也不等于浦东→美国。先落实每个指数的观测日、授权历史和允许发布的派生结果，再做周模型。美国→中国另建目标，供需和运力利用率不能从正向航线反推。

**学术证据对实现的影响。** [Cho 等关于仁川→洛杉矶/法兰克福的研究](https://www.kci.go.kr/kciportal/ci/sereArticleSearch/ciSereArtiView.kci?sereArticleSearchBean.artiId=ART001666077)说明按航线检验油价及其滞后比设一个全球统一系数更合理；[基于 CASS 的国际航空货运价格预测研究](https://www.kci.go.kr/kciportal/landing/article.kci?arti_id=ART001852456)使用顺序分割的训练与验证月份，给出了先用单变量季节模型对照的理由。两者的航线和估计系数均不能移植成今天的中美预测。[空运需求预测与航空公司运力决策研究](https://arxiv.org/abs/2407.20192)启发我们用经营结果衡量预测价值，但其目标是需求，不能引用其结果支持价格准确率。
