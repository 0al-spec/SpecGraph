"""Reviewed file sets by skill. Prepend fingerprints with their source revision on updates."""

KNOWN = {
    "specgraph-adopt": (
        "f45f1c3d76058e1bc36de20fb4de8eef32db5c26221ae64b00141c7878577b67",
        "70fdfe1825c4ec143c2edb66b01f352f1ac165da5e968299a90483a2e53b54c3",
    ),
    "specgraph-bootstrap": (
        "faa947023b5fc6de932c55d0b53344c01529611dd3932cc4eea31520ba31d2bc",  # e5a1d06373
    ),
    "specgraph-conversation-notes": (
        "41bf7718b8b3fc22f5b59db0808352fc4b48761b0b77eddb080e9ff1623f1781",  # 39b66a60ad
        "3a6a78f83fbddf84118f6d8b8cf44c6785f0241ee4786a46e6fe72be46a0d4b1",  # ae423c62e1
        "58c5164fbb48136bc33348d423955e4635fc1fed8361498b9c94ccfcd529f6a8",  # e66c8ad6a8
        "b80cdee480dfb88b595874e1ca20910d66a4a053068b057cf10aaab2642789f0",  # 26886fc22b
    ),
    "specgraph-criterion-evidence": (
        "a7081273114f2fcd3db6ed37b2d369be78dd67b0d1aac1cc9f086f14647ca6f0",  # 291d14341b
    ),
    "specgraph-project-ontology": (
        "64f5874c3a709dc99beb3377bd5b7a7e14de4fa1f3d51ede15fa4527e15da11f",  # d979a51958
        "efc5ff8ec17c467d885afc862c8adbc0fa528e1575036570db345367adf4e416",  # 062abe8790
        "a55a2beb0177e7c71abae119b0893f61123c59a23042d3633fecf0d600da7624",  # 6cb4615886
        "420a42e87f316b0cb44a8c01093581034c0046beed7ff15cd876b4ed6ff2cbd1",  # 26efbd8bd6
        "a1f210a3be8eb5d60cbe863d38c0dd496ec4afa28530b25194454fb63ee1c55b",  # 002eb0691b
        "7ba9c22bf34b69ea888969c0513e9c85c6cf3ffa3d52f4a84bcb5002166cee29",  # b1583e5808
        "a0c1337c951b72dc1dd7aa0fad2aafb4ba712e1cbf5817534eb9cf0ffb060885",  # 43ea8e9297
        "3b79e0eee1991d30d3dcfaf6cee6f8bb2860c7dc4a4c9144a76e983073bd92b1",  # 562342bba9
    ),
    "specgraph-supervisor": (
        "cd71e358e2861d1e0f949bc3577f56f997180ec7ebc579e6aabcd40cab7a88c7",  # e5a1d06373
        "a5e9c8ef8eaa3246d3b00b1f025ac8a4602bedd4f3d13ac930bc22b68975f320",  # e0f82ac150
        "a367003ac6bbfcf0b39fbdaa0902d37e3257227cb0a076da5d568de883e680be",  # 87dfcfe587
        "bf52acebf3dd0837077c41bdd8eaddec248fa50ac914c20d1dea20604e676e0a",  # ad86db774d
        "52aafe8786276c077b654472395009c7d76742b2a8fcd7a57158d4094b717819",  # 291d14341b
        "b6fd86b6c5efcae998e0288f48fbce70d614570955e31d08590699097cda778a",  # 1977d22a60
        "2a054468fa6eb240c5f9e6b236b87950c656fe81a5d1927cf200a595f9e8e443",  # d1916b3b76
    ),
    "specgraph-supervisor-apply-split": (
        "82c0461b3393ad4add5825efe68c461aae8a18a8422ab1e1291d679e8074843a",  # e5a1d06373
        "a501f46546b45a244d06eb16a9497c5630666ce3d36a6dffedf7db787c8abc0f",  # d1916b3b76
    ),
    "specgraph-supervisor-branch-continue": (
        "b2d663b4c5afe06f64cefb626027a245606d4dc63cd44f57893b843794f6665e",  # e5a1d06373
        "7a7ac77d4f9282769e7afdcbcf987340e06418d85e442f8f09dd744d36d56ab4",  # d1916b3b76
    ),
    "specgraph-supervisor-child-materialize": (
        "6e7118ef868571f5e05e5cccac5a4b363be8791387a9ae55fc83ca8167649831",  # e5a1d06373
        "e5059331c8c7732f56f6e485c2a1f9807662610a33a4d5c8dfe7f4dd1eba9ad1",  # d1916b3b76
    ),
    "specgraph-supervisor-gate-review": (
        "2f692ce7a8c4f613394c6fd9a0ce40bba75e9ac246ce206a90f62cdc6396d7d2",  # e5a1d06373
        "04558101485fdef34c9c5584d798f01847272148f1fd4700a5578328cdf04fac",  # d1916b3b76
    ),
    "specgraph-supervisor-plateau-detect": (
        "b3649178e9e161b9d50c7ebee06a86a55175c508232ebb7d352aa6a59178e2ae",  # e5a1d06373
        "749adbd341d66783e67b91eb4c7ab1c6781ef8e6eed5f3cb115875f08c346ee1",  # d1916b3b76
    ),
    "specgraph-supervisor-runtime-debug": (
        "9217af3e04777190a738132aca8705a9cfb0edde93ab6a83279e037a149299c3",  # e5a1d06373
        "f775e6bfc93b8724db8c932dbb780be4bb68adb56703b4e8f28b704edbd6e0f9",  # d1916b3b76
    ),
    "specgraph-supervisor-split-proposal": (
        "ffd32da5c91ab0b0dfd526df9e74c2f1e8d485eb5f347cf32c4b5318149cfe35",  # e5a1d06373
        "9306728cf56f78cb5398dafb849f95461124c600863d9161e231d25a45bffc84",  # d1916b3b76
    ),
}
