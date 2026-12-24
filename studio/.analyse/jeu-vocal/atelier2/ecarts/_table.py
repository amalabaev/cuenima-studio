"""31 prises du kit V2. Empreintes SHA-256 du WAV public et de sa fiche réduite.

Les modèles, la parole écrite et les signaux ne sont pas reproduits ici.
"""

REFERENCES = {
    "age/mamie_07_v": (
        "adb80ed32a067c6e3b2a4cb01cbdaac6537607cfe69dfd260a93bc56de39e539",
        "3b3b039684881304fb18e986a28d28e240648389dad9e908e050ca32a005560a"),
    "age/mamie_08_d": (
        "57620879acad73db2134b76ab02498371d631c49cefe9eb68108900c43e4528d",
        "473bbd4ab703351dcebfaee59ecd3d1decb6f107c2044384a120b0ae7dabaff4"),
    "age/mamie_14_d": (
        "4b9329dc0b878188a4d1b3714ac1e2b3989eff204e95f3f0246c130b7321e87d",
        "7969d82b026e9a4bc7aa1357ceed21fba75c551a584363c5f8b1c17e1362f535"),
    "murmure/I_01_jeu": (
        "336ab81ea30cdfdd2d8e0d0c875e0a8caf7e187aa5c8d1dad194385eeeb1e0be",
        "530d2f1eaa36b7962396974f5a050df611453f61cc9e5ba78bfe85e0c2d545d0"),
    "murmure/I_05_jeu": (
        "af8d0ac607976e3d7235c9d22a27fd08df063384f053290fb8cf759d5122c72b",
        "58d927ab61c34338b11f2208be28089bbe3ffb90dc4f223d0de537d1db57e29b"),
    "murmure/L_01_jeu": (
        "3a8cde872527374e0f4541d66193df8014714fa2a03994ce47107a8f384c5294",
        "467997253d78c5b97a32927f95f6a663f96c31bb3ae5bc14ab160c014fb2e027"),
    "murmure/L_05_jeu": (
        "24d4667270b15118668a291c9adb6e4b13fe951b74f90bb8ad3cae34911083e9",
        "cbd2c910304659f3751d00adee035d96fb4688798cbb83ab515297b40c17218b"),
    "murmure/M_05_jeu": (
        "cc5283d57b24215872f0db323ad5f67cfb66c10d1febae7c5834a3363345a84f",
        "6d01cb7aefe923cba0d705ede92850669746e4b7ae14205e9372e1d3d93f7d45"),
    "murmure/M_06_jeu": (
        "4d3d1b59c4d3d8fa3761d60de1a882ac74d41b3137262627f3fd3e06a1a66e29",
        "7744bbc3c0596d3dba66042fc7b430c327f5ed83a867547a30a2512ba7d1dbc3"),
    "nuances/I_03_jeu": (
        "b184abd56d6c3a6f6f55214de5246576cba763c02cec4fb872128df9bfe37810",
        "619c022b2ed8d014c4abeef6866f6ac7757889b021df82bdc67df619fef07da4"),
    "nuances/I_05_jeu": (
        "4b601c09aa8c0307f21f381c9dd09a2bd9283644a15298377ce0a1b991051aae",
        "a2d29ed3f0bf7bb22439ae3c0f33ef841a74b0ee8d79e7a97aa7cf1da514c3b6"),
    "nuances/I_06_jeu": (
        "a88e1c5d2564a5f0bd2827ba94b2b269d0afd81a70752bd0ce47afc5e1117aef",
        "a941ce1858e8ae7ab75d15ff0b343884e104fa4c1de89c1247a3a01e1d83402a"),
    "nuances/L_01_jeu": (
        "3dd4b20defb0c9b10c03a2e0a3475f4ef57990f1a172710a7c8af04150e43ee9",
        "a5f1c7cd205b21b73b11ab61b7ce5b10535ce20010755e82db4ef7223de32c12"),
    "nuances/L_05_jeu": (
        "7ea43464aebe3f54549ed398a8796510dcca6aba25d23534974471c3bce40c1c",
        "ebcd8f9e9ab77295f4e7812160c02bdd4b42210a046074b41416d8b83bb57f1a"),
    "nuances/L_06_jeu": (
        "b355f4959c7e1b181239b523e75e01b9c427e262aa091664f709f992552083fc",
        "8320f3652d23554fc581b6e104d883e3a0cbe898d9b733e2b51d8406c09120b3"),
    "nuances/L_07_jeu": (
        "af298ed17d6d4d95779312326375b01e85b4b25bbe93ffa8a4800b42072cac7e",
        "064509bdb15be654587cfdbc5a85aab2b06c062954a17a426b79aaae9cb4bbbd"),
    "nuances/M_01_jeu": (
        "f2fbc74e9837e52598b82965d8f65afc9d7f4ab79a153c1b1b47bd9ac971efd9",
        "7c22d56e655f2d4d10ae45e7deaa6bc3b25bdb9750108b6cde303d0ec90a8862"),
    "nuances/M_05_jeu": (
        "7e4a55fc859f1ef9cb3582dd3957813c3a7e478b2c861dc827a81902fc2cf66f",
        "d76b5589cc331e3c4ed1c4ebbccb68bb4ab822e81173294a69e25c7c41abf136"),
    "nuances/M_06_jeu": (
        "acbb82932e867d6f15734333ead5930f7c0f5e862c94359dffdbc1bc49979bdb",
        "8767db83248e9e63017769db175348d39b67c2f1cdb0d8304bdc3e8d777aea7b"),
    "portraits/essai_I_d2": (
        "e3b11570030185001388363dd3d7415a854202deb3868c65df0273be13712caa",
        "62367d327bf03be33477538a5b24ac184b1121b85ca8e4e7f667d295db1d27e2"),
    "portraits/essai_I_d3": (
        "561fdeb16cf07f9f092b171169a32db83a2df1b9087a2d4202bec06906e30eed",
        "bfc7c811af7db2ed5c96f3ffe99c5cbccf7b03922a6c7471fb4a1274873c5e23"),
    "portraits/essai_I_d5": (
        "abb66c0acaf9b6d93068b01d8d041263cbed591db53dbed3d44bf15743b1555f",
        "96ca6b58e47d66716ffcf146d06165b17f1d5e6bb6eb132d118f97ee76f9d956"),
    "portraits/essai_I_d6": (
        "c26f0e9251f78b56f2f8856a606be065b0b3a6a546d97e2219d115b7e2603c6d",
        "74757857017a4ecb73410d4bc8918d5b4a30bda6fe4fee6912efaff6a7b2289d"),
    "portraits/essai_I_v1": (
        "0aebea2c4dee1be5b52d46ac9c56fb87e657b1a342e3e4b0afdfcea7420a644e",
        "202f5ac96f2aabfdb954c51ca080d0557442e17039d3cfce42df08afa5ba557b"),
    "portraits/essai_I_v4": (
        "35e999b2801d9dcc37bdb7625d0f60321b30626874f35661f7b89e1ab7aae40f",
        "2c476a3679058ee1baf72b14b5d1c3147e0e6a9ad45549430a87d9379b0777fd"),
    "portraits/essai_I_v6": (
        "e290b51ff1ce7eea088736bf03ad2ca6a1c3e4cdc76c2985b19b7450ce705a9d",
        "940380e193a91a91bcbaa3778aad87ce7e35e166fd8929c27fc65452ac213e62"),
    "portraits/essai_L_d1": (
        "0b24fa965b5f87709fdca71810d2959ed4c75108a3fa6b26cda164d9ec8cf9e1",
        "44d62c6cb37ee2f50b42e89df698a9f8d391609090e029743b24a1a2e69137c9"),
    "portraits/essai_L_d6": (
        "8243ee11d1b1d5710a2504b2da82d3d6f7c7cb1aa8221833c0de5908ac16c6fe",
        "d356d3553c7d32db6870063adf6f9aa4e4d1df6d2ac5e922a1bc43f10a4456ff"),
    "portraits/essai_L_v6": (
        "d74890fb5b28ea213b784151fa70120cfeec9a80aed52455fa7e89da525e3253",
        "a77b83d41d0e97e7e8a4448ba1483fea035d7845986d170d75d434a9722ba383"),
    "portraits/essai_M_d1": (
        "b6b46d09184f8c8215023bf64c5ad2f8286351f97b6faf802e8a25c546114fc3",
        "ce2761547a982ad5f2c22a9718d0f3b715b5c88d08416187508bdd154278c6a7"),
    "portraits/essai_M_d4": (
        "d2daa3cbd85a7c8d79f09bacc1a89072e0f040f5c7fa97a2b6b076f9f63ef75d",
        "834abbd5a695a70b4a1325f4e43c25402cf647a6f4ef392137a91bead690b938"),
}
