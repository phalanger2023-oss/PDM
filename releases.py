"""Notes de version de l'éditeur PDF : source unique de l'historique affiché sur le site.

RÈGLE : une seule mise à jour PAR JOUR. Si plusieurs modifications sont livrées le même jour, elles sont
regroupées dans la même entrée (la plus récente, en tête) et la version n'est incrémentée qu'une fois.
Une nouvelle entrée n'est créée que pour un nouveau jour (ou si l'utilisateur le demande expressément).
Catégories : nouveautes, ameliorations, corrections. `date` : AAAA-MM-JJ (None si inconnue).
"""

RELEASES = [
    {
        "version": "2.0.0", "date": "2026-12-13",
        "nouveautes": [
            "Listes dans les zones de texte du PDF : « - » ou « * » + espace pour une puce, « 1. » pour une liste numérotée, Entrée continue la liste (deux fois pour en sortir), Tab / Maj+Tab pour le niveau, Ctrl+Maj+8 / Ctrl+Maj+7 pour mettre ou retirer puces et numéros sur plusieurs paragraphes ; titres avec « # », « ## », « ### » + espace (ou Ctrl+Maj+1 / 2 / 3, Ctrl+Maj+0 pour revenir au texte) ; mise en page au clavier : Ctrl+Maj+L / E / R (gauche, centré, droite). Dans le PDF enregistré, les lignes repliées d'un élément de liste retombent sous le texte.",
            "Feuilles parallèles : quand elles ne sont pas affichées, elles se rangent derrière leur page, un peu vers la droite et en transparence ; un clic sur la partie qui dépasse (ou la touche S) ouvre la feuille.",
            "Mode hors ligne : PDM et les documents déjà ouverts se rouvrent sans réseau ; vos modifications sont gardées sur l'appareil (« Hors ligne : gardé ici ») et partent toutes seules au retour du réseau.",
            "Zoom fluide : l'agrandissement est progressif et la page ne se recharge plus (plus de flash blanc) ; l'image nette remplace l'ancienne d'un coup, et la position reste centrée sur le point visé.",
            "Saisie rapide (bouton éclair ou Alt+J) pour un journal de classe : tape par exemple « ven EN idioms ex 4 ; MATH test géométrie » et chaque texte s'écrit tout seul au bon jour et à côté du bon cours (périodes doubles comprises). Jour : lun… ven, hier, 12/12 ; sans jour = aujourd'hui. Un numéro de période marche aussi, et rien n'est codé en dur : PDM lit les codes déjà écrits dans la page. Le raccourci Alt+J marche partout dans PDM, même sans ouvrir le document : le texte est alors écrit directement dans ton journal de classe (le dernier utilisé avec la saisie rapide), et DeepWell peut aussi l'envoyer. La barre affiche le journal utilisé (clique dessus pour en choisir un autre). Si tu saisis un même cours une 2e fois le même jour, le texte passe à sa 2e heure ; Entrée sur un champ vide recopie le dernier texte sur la 2e heure (rien pour un cours d'une heure). Jours : hier, avant-hier, demain, après-demain, +3 / -2, « ven prochain », « mar passé », « lun s+2 ». « /étude ven EN » barre (ou rétablit) un cours annulé, et « /rempli demain » ouvre un tableau pour remplir toute une journée (une ligne par période) ; « /rempli tout ven » ouvre d'un coup tous les jours encore vides jusqu'à vendredi, en ignorant ceux déjà remplis, même à moitié. La barre suit ta couleur d'accent personnalisée.",
            "Mode Noël : guirlande lumineuse qui pend en haut de l'écran, neige douce en fond, accent rouge et couleurs d'interface de saison (crème chaud en clair, vert sapin en sombre ; le noir profond reste noir, et une palette que tu as choisie reste prioritaire). Il se met tout seul du 1er décembre au 6 janvier ; Réglages → Apparence → Mode Noël pour l'activer, le couper ou garder la guirlande sans neige. Un accent que tu as choisi reste prioritaire, et la neige s'arrête si l'appareil demande moins d'animations.",
            "PDM 2.0 : une nouvelle esthétique plus sobre et aérée (barre du haut fine, outils en pilules douces, fenêtres floutées et arrondies, petits mouvements discrets) et un éditeur de formules complet.",
            "Formules mathématiques, physiques et chimiques (touche M ou bouton Σ) : saisie « Visuel » ou « Code » (Ctrl+E pour passer de l'une à l'autre), clavier de symboles, exposants et indices corrigés, formules récentes, gabarits personnels, enchaînement automatique des formules sur une feuille (Entrée ou Maj+Entrée ouvre la suivante).",
            "Feuilles de développement liées à chaque page (blanches, à lignes ou à carreaux), affichées à droite de la page ou seules ; panneau des pages refait (sélection multiple, tourner, imprimer, dupliquer, réordonner par glisser-déposer, pages blanches).",
            "Mode présentation (touche L) et sommaire du PDF (touche O) ; nouveau PDF vierge ; documents texte enrichis (saisie façon Markdown, rechercher/remplacer, formules).",
            "Compte DeepWell : PDM fonctionne avec un compte DeepWell et vos réglages vous suivent sur tous vos appareils. Réglages → Édition → « Texte par défaut » ; Ctrl+Entrée / Maj+Entrée dans les zones de texte ; « Légende des icônes » dans l'Aide.",
            "Clavier : PDM détecte tout seul votre disposition (français, belge ou autre) et s'y adapte : chiffres sans Maj dans l'éditeur de formules (y compris § et ! du clavier belge), touche « ? » de l'aide, Ctrl+Maj+7/8 pour les listes. Réglages → Clavier permet de forcer Automatique / Français / Belge / Autre.",
            "Notes de version : le lien en bas de l'accueil affiche la version et une pastille rouge quand il y a du nouveau depuis ta dernière visite. La fenêtre s'ouvre sur ce qui est nouveau, avec filtres (Nouveautés / Améliorations / Corrections), nombre d'entrées par version et « Tout déplier / replier ».",
        ],
        "ameliorations": [
            "Notes de version : champ de recherche (sans accent ni majuscule, plusieurs mots possibles) qui ne garde que les lignes concernées et surligne les mots trouvés.",
            "Statistiques pour DeepWell : PDM lui envoie le nombre de documents ouverts, ajoutés, téléchargés et annotés. Seul un code court non réversible, le type d'action et un nombre sont transmis : jamais le nom ni le contenu d'un document.",
            "Accueil : tous les aperçus de documents ont la même taille ; section « Récents ».",
            "Feuilles parallèles toujours à droite de leur page en lecture normale, miniature à côté de celle de sa page dans le panneau des pages.",
        ],
        "corrections": [
            "Raccourcis de listes et de titres : ils marchent aussi avec un clavier virtuel (tactile), et Ctrl+Maj+L / E / R aligne une zone de texte seulement sélectionnée.",
            "Zoom fort ou feuilles parallèles sur un PDF mélangé (pages portrait et paysage) : toutes les pages restent centrées sur le même axe et la vue s'ouvre au milieu, au lieu de coller au bord gauche.",
            "Saisie rapide : « DC étude » (jeudi, vendredi) s'appelle « étude », comme le mercredi (tableau /rempli, /étude et saisie par code).",
            "Pages paysage : à l'ouverture, la page la plus large tient à l'écran (même avec le panneau des pages) et reste centrée, sans défilement de côté.",
            "Mode « Éditer le PDF » plus fiable : l'analyse du PDF est réessayée en cas d'échec passager (avant, le mode restait vide jusqu'au rechargement et pouvait faire perdre les modifications du brouillon), et elle est gardée en mémoire côté serveur pour les gros documents.",
            "Le retour à la dernière page consultée refonctionne même sur les gros documents (la page 1 provisoire du chargement n'écrase plus la vraie) ; PDM est plus léger à fort zoom (la mémoire des images de pages est limitée).",
        ],
    },
    {
        "version": "1.9.1", "date": "2026-12-12",
        "nouveautes": [
            "Réglages → Édition → « Texte par défaut » : police, taille et couleur de départ des zones de texte. Ça ne remplace JAMAIS les réglages d'écriture déjà enregistrés dans chaque document : seuls les documents qui n'en ont pas encore s'en servent. Bouton « Prendre les réglages actuels » pour reprendre ceux de la barre de texte.",
            "Zone de texte : Ctrl+Entrée fixe la largeur maximale à la largeur actuelle de la zone ; Maj+Entrée passe à la ligne sans changer la largeur (Entrée seule garde son comportement).",
            "Compte DeepWell : PDM ne fonctionne plus qu'avec un compte DeepWell (la connexion locale est coupée dès que DeepWell est relié), et vos réglages (apparence, texte par défaut, formules récentes et gabarits…) sont rattachés à ce compte : vous les retrouvez sur n'importe quel appareil.",
            "Aide : nouvelle « Légende des icônes », construite à partir des vrais boutons (barre du haut, panneau des pages, calques).",
        ],
        "ameliorations": [
            "Feuilles parallèles : en lecture normale, la feuille s'affiche toujours à droite de sa page (même avec « Feuille seule »), et dans le panneau des pages (P) sa miniature est à côté de celle de sa page, plus en dessous.",
            "Accueil : tous les aperçus de documents ont maintenant exactement la même taille (récents et grille) ; un titre très long ne grossit plus une carte.",
        ],
        "corrections": [],
    },
    {
        "version": "1.9.0", "date": "2026-12-07",
        "nouveautes": [
            "Formules sur une feuille : elles s'enchaînent comme une liste, sans avoir à les placer. M ou Entrée ouvre la suivante juste dessous (même départ à gauche) ; si une formule grandit, celles du dessous sont repoussées ; si la feuille est pleine, la suivante passe sur la feuille d'après.",
            "Éditeur de formules : sur un clavier AZERTY, la rangée des chiffres donne 1 2 3… sans Maj et & é \" ' ( - è _ ç à avec Maj (réglable). Exposants corrigés : x^10 reste un seul exposant, Espace (ou =) en sort ; le menu affiche de vrais exposants et indices, et propose des symboles et structures plutôt que des formules toutes faites.",
            "Réglage « Côte à côte » : en lecture normale, la feuille d'une page s'affiche à droite de celle-ci (elle apparaissait en dessous après la réouverture du document).",
            "Mode présentation : touche L, le PDF passe en plein écran, une page à la fois (flèches, Espace, Entrée ou clic pour changer de page ; Échap pour quitter). Touche O : sommaire (signets) du PDF, un clic mène à la page.",
            "Formules : formules récentes (Ctrl+Alt+7) et « Mes gabarits » (Ctrl+Alt+8, étoile ☆ ou Ctrl+Maj+S pour garder une formule, clic droit pour la retirer) ; Alt+1…9 insère le gabarit numéroté de la catégorie affichée ; Maj+Entrée termine la formule et en ouvre une nouvelle juste en dessous, pour dérouler un calcul ligne par ligne ; les formules enchaînées s'alignent automatiquement sur leur premier « = » (réglable dans Réglages → Feuilles et formules) ; quelques gabarits en plus (texte, moyenne, écart-type, identités remarquables).",
            "Les pages flottent un peu plus (ombres plus douces), les fenêtres et l'éditeur de formules apparaissent avec un petit mouvement discret (désactivé si votre système réduit les animations).",
            "Panneau des pages refait : une petite barre en haut (tout sélectionner, ajouter une page blanche, menu « Plus »), une case à cocher sur chaque miniature (ou Ctrl+clic, Maj+clic pour une plage) et, dès qu'une page est choisie, une barre d'actions : tourner à gauche ou à droite, imprimer, télécharger, dupliquer, télécharger à l'envers, supprimer.",
            "Réordonner les pages : glisser-déposer une miniature (ou toutes les pages choisies d'un coup) à la nouvelle place ; ou clic droit → Monter / Descendre (utile au doigt). Les zones, formes, notes, surlignages et épingles suivent la nouvelle numérotation.",
            "Pages blanches : un « + » apparaît au survol entre deux miniatures pour en insérer une à cet endroit ; le bouton du panneau en ajoute une après la page affichée ; clic droit → Page blanche avant / après. Elle prend le format de la page voisine.",
            "Impression : des pages choisies (clic droit ou barre d'actions) ou de tout le document (menu « Plus » du panneau), avec vos annotations.",
            "Nouvelle esthétique plus sobre et aérée : barre du haut fine, groupes d'outils en pilule douce, boutons et champs arrondis, menus plus légers, miniatures et fenêtres harmonisées. Vos couleurs et votre arrondi personnalisés restent prioritaires.",
            "Feuilles de développement : touche S (ou clic droit sur une page → Ajouter une feuille) crée une feuille parallèle liée à la page affichée, blanche, à lignes ou à carreaux (choix dans la barre du bas). Plusieurs feuilles par page, empilées l'une sous l'autre. Deux affichages : feuille seule au centre avec le cours estompé à gauche, ou cours et feuille côte à côte (Maj+S pour basculer). Un clic sur une miniature du cours ramène aux pages de base. Au téléchargement et à l'impression, chaque feuille suit sa page, l'une après l'autre.",
            "Formules mathématiques, physiques et chimiques : touche M (ou le bouton Σ) pose une formule à l'endroit du curseur. Deux saisies au choix, avec Ctrl+E pour passer de l'une à l'autre : « Visuel » (taper x^2, 3/4, sqrt… se transforme en vraie formule, Tab passe au champ suivant, clavier de symboles) ou « Code » LaTeX avec aperçu en direct. Des gabarits prêts à cliquer (analyse, algèbre, géométrie, physique, chimie : H2O, réactions, équilibres, unités…). Ctrl+Entrée ou Échap termine. Une formule se déplace, se redimensionne, se tourne et se copie comme une zone de texte, et elle est dessinée en vectoriel nette dans le PDF téléchargé ou imprimé, tout en restant modifiable (double-clic).",
            "Réglages réorganisés en quatre onglets (Apparence, Interface, Édition, Feuilles et formules) : libellés sous les outils (icônes seules ou icônes + texte), zoom à l'ouverture (dernier zoom ou largeur de la fenêtre), fond et affichage par défaut des feuilles, taille et mode de saisie par défaut des formules.",
            "Nouveau PDF vierge (bouton sur l'accueil) : nom, format (A4, A5, A3, A6, Lettre, Legal), orientation, nombre de pages et fond blanc, à lignes ou à carreaux ; le document s'ouvre aussitôt, prêt à annoter.",
            "Documents texte enrichis : saisie rapide façon Markdown (# + espace = titre, - + espace = puces, 1. + espace = liste numérotée, > = citation, --- = séparateur), interligne, changement de casse, formules (Σ ou Ctrl+M, chimie comprise, insérées en image nette), rechercher/remplacer (Ctrl+H), saut de page (⏎, respecté à l'export PDF et Word), compteur de mots, et raccourcis : Ctrl+Alt+1/2/3 titres, Ctrl+Alt+0 texte normal, Ctrl+Maj+7/8 listes, Ctrl+Maj+L/E/R/J alignements, Ctrl+K lien.",
            "Accueil : une section « Récents » sous « Reprendre où vous en étiez » pour retrouver vite les derniers documents ouverts.",
        ],
        "ameliorations": [
            "Fenêtres de dialogue, menus et messages plus soignés : fond flouté, coins très arrondis, apparition douce.",
            "Logo de fond de l'accueil : s'affiche désormais aussi sur Chrome OS même si le logo reçu est un SVG « nu » (sans xmlns ni taille), un logo tout blanc est assombri, un logo illisible est remplacé par celui de base, et le fond est un peu plus visible.",
            "Le numéro de la première page, les épingles et « tout télécharger à l'envers » restent disponibles, regroupés dans le menu « Plus » du panneau des pages.",
        ],
        "corrections": [],
    },
    {
        "version": "1.8.0", "date": "2026-12-03",
        "nouveautes": [
            "Sélection multiple façon Canva : Ctrl (ou Maj) + glisser sur le vide d'une page trace un cadre qui sélectionne les zones de texte et les formes touchées ; en faire glisser une déplace tout le groupe d'un coup.",
            "Rotation : une poignée ↻ apparaît au-dessus de la zone de texte ou de la forme sélectionnée (Maj : par pas de 15°, double-clic : remettre droit). Lignes, flèches et tracés tournent aussi. La rotation est conservée dans le PDF enregistré.",
            "Clic droit sur une miniature de page : tourner à droite ou à gauche (90°), copier la page (image), dupliquer, supprimer, télécharger. Ctrl+clic ou Maj+clic pour en choisir plusieurs. Le PDF d'origine est copié dans les brouillons avant toute modification de pages, et les zones, formes et surlignages suivent la nouvelle numérotation.",
            "Surlignage au doigt sur écran tactile : sélectionner le texte (appui prolongé) puis marquer une courte pause suffit à le surligner.",
            "Nouveau look, plus proche de DeepWell : accent bleu, états actifs teintés, coins plus doux, survols fluides, miniatures et menus harmonisés (vos couleurs personnalisées restent prioritaires).",
        ],
        "ameliorations": [
            "Les pages dont le PDF est lui-même tourné reçoivent maintenant les annotations au bon endroit (conversion vue ↔ page à l'enregistrement et à la lecture).",
        ],
        "corrections": [
            "Surlignage : le texte des zones de texte ajoutées peut être surligné (il était ignoré).",
        ],
    },
    {
        "version": "1.7.3", "date": "2026-12-01",
        "nouveautes": [
            "Vérification des sources (Ctrl+Alt+S) : compare chaque référence de la zone sélectionnée (ou de tout le document) aux 4 modèles du cours — livre, article imprimé, article d'internet, vidéo — et dit ✔ conforme ou ✖ avec ce qui ne va pas (point, parenthèse, date, « Consulté le jj/mm/aaaa sur », [vidéo], italique du titre…). Sans IA, tout se passe dans le navigateur. Pour une source fausse, une proposition corrigée est affichée (choix : livre, article imprimé, article d'internet, vidéo), à copier ou à mettre à la place du texte.",
            "Pense-bête des sources (Ctrl+Alt+P) : un petit panneau rappelle les 4 modèles, des exemples et les astuces du cours ; rappuyer le ferme ou le rouvre. La vérification (Ctrl+Alt+S) est plus souple : organisations et plusieurs auteurs, date inconnue (s.d.), parties à compléter entre crochets.",
            "Correcteur orthographique : Ctrl+Alt+C l'active dans toutes les zones de texte, Ctrl+Alt+X le désactive partout (par défaut : seulement la zone choisie).",
            "Aide (menu ⋯ → Raccourcis clavier) mise à jour avec tous les raccourcis : copier-coller, sélection multiple, alignement, molette, vérification des sources, correcteur.",
            "Aligner plusieurs éléments : Ctrl+clic (ou Maj+clic) sur des zones de texte et des formes pour les grouper, puis clic droit sur l'un d'eux. Menu : aligner à gauche / à droite / en haut / en bas, centrer horizontalement ou verticalement sur l'entre-deux (le milieu de l'ensemble), centrer sur la page, et répartir régulièrement à partir de 3 éléments. Tout s'annule avec Ctrl+Z.",
        ],
        "ameliorations": [],
        "corrections": [],
    },
    {
        "version": "1.7.2", "date": "2026-11-30",
        "nouveautes": [
            "Inverser l'ordre des pages : bouton « ⇅ Inverser » en haut des miniatures (tout le document, téléchargé de la dernière page à la première) ; pour quelques pages seulement, Ctrl+clic sur les miniatures puis ⇅ dans la barre de sélection.",
        ],
        "ameliorations": [
            "Clic molette maintenu + glisser : on se déplace dans la page dans tous les sens, comme avec une main (le défilement automatique du navigateur ne s'enclenche plus).",
            "Disposition « Photoshop » (option, menu ⋯ → « Disposition ») : la colonne d'outils passe à gauche et les réglages de l'outil (texte, formes, dessin, surlignage) passent en barre horizontale en haut. Un clic bascule, le choix est mémorisé ; sur petit écran et téléphone, rien ne change.",
            "Écran tactile : un appui long sur l'outil Texte puis un glissement dessine une zone de texte de la taille voulue (un doigt qui bouge tout de suite fait défiler la page, comme avant).",
            "Couleurs favorites : le menu se déplie dès que la souris passe sur la flèche ▾ ; un clic le garde ouvert.",
        ],
        "corrections": [
            "Coller du texte dans une zone de texte en cours d'édition ne crée plus une deuxième zone en plus.",
            "Copier-coller d'une zone de texte, d'une forme ou d'un groupe : l'élément se colle sous le curseur de la souris (coin haut-gauche), dans la page survolée, au lieu d'un endroit décalé au hasard. Ctrl+D garde le léger décalage.",
            "Couleurs prédéfinies : choisir une couleur dans la fenêtre du navigateur (Chromebook, écran tactile) recolore maintenant bien le texte, même quand le navigateur n'envoie que le choix final.",
        ],
    },
    {
        "version": "1.7.1", "date": "2026-11-29",
        "nouveautes": [],
        "ameliorations": [
            "Barre du haut : elle reste sur une seule ligne d'outils (plus la ligne des calques), quelle que soit la largeur de l'écran. Quand la place manque, le nom du document se raccourcit puis les éléments secondaires se resserrent ou disparaissent.",
            "Très petit écran (téléphone) : deux lignes seulement au lieu de quatre ou cinq — documents, nom, annuler/rétablir, télécharger et menu en haut ; outils, panneau et recherche en dessous. Le zoom se fait au pincement.",
        ],
        "corrections": [],
    },
    {
        "version": "1.7.0", "date": "2026-11-27",
        "nouveautes": [
            "Télécharger seulement certaines pages : Ctrl+clic (ou Maj+clic pour une plage) sur les miniatures, puis « Télécharger N pages » (un PDF « -extrait » avec les annotations).",
            "Lignes et flèches en deux clics : un clic pour le premier point, un clic pour le second (Échap annule). Le glisser fonctionne toujours.",
            "Panneau d'options masquable (bouton dans la barre du haut, retenu d'une visite à l'autre) et réduit aux symboles : plus de texte, les noms sont dans les infobulles.",
            "Fenêtres internes pour saisir une note, un lien, un tableau, la première page ou confirmer : plus de boîtes du navigateur (Entrée valide, Échap annule).",
            "Les réglages d'outils (police, taille, couleur, interligne, trait…) sont retenus par document.",
        ],
        "ameliorations": [
            "Une zone de texte qu'on vient de créer n'a plus de limite de largeur : elle s'élargit seule jusqu'à Entrée ou jusqu'à ce que tu tires sa poignée de largeur.",
            "Un clic sur une zone de texte la sélectionne en entier (déplacer, copier, dupliquer, couleur…) ; double-clic, Entrée ou F2 pour écrire dedans, Échap pour sortir.",
            "Changer la couleur : sur une zone entière, sur les mots sélectionnés dans la zone, ou sur plusieurs éléments sélectionnés d'un coup (y compris les paragraphes du PDF).",
            "Taille de police jusqu'à 1 point.",
            "Le zoom garde le point sous le curseur (ou le centre) exactement en place, en vertical et en horizontal.",
        ],
        "corrections": [
            "Surlignage : plus de rectangles en double (couleur plus foncée) ni de bandeau couvrant toute la page quand la sélection traverse deux pages.",
            "Mise en forme (souligné, gras…) et création de zone ne déplacent plus la vue sur le côté.",
            "Sélectionner une zone de texte désélectionne la forme précédemment choisie (la sélection multiple ne mélange plus les deux).",
        ],
    },
    {
        "version": "1.6.1", "date": "2026-11-25",
        "ameliorations": [
            "Barre du haut plus fine : la ligne des calques est fusionnée avec la deuxième ligne (calques au centre, compteurs à droite).",
            "Zone de texte : en cliquant, la zone s'ouvre à droite du curseur, avec le curseur au milieu de la hauteur de la première ligne (création plus précise).",
        ],
        "corrections": [
            "Ctrl+Z / Ctrl+Y depuis un champ du panneau d'options (taille, couleur…) : annulaient la saisie du champ et ajoutaient une étape ; ils annulent maintenant le travail, comme partout ailleurs.",
            "Balayer vers la droite au bout du document ne tire plus l'interface dans le vide (plus d'effet élastique sur les côtés).",
        ],
    },
    {
        "version": "1.6.0", "date": "2026-11-24",
        "nouveautes": [
            "Sauvegarde : une copie automatique de tous les documents chaque jour (7 jours gardés sur le serveur) et, dans le menu « Plus », un bouton « Télécharger une sauvegarde (zip) » pour garder ton espace chez toi.",
            "Pages épinglées : sur une miniature, l'étoile ☆ épingle la page ; les pages épinglées s'affichent en haut de la barre latérale, un clic y emmène. Gardé par document.",
            "Numéro de la première page : pour les documents en plusieurs parties, « 1ʳᵉ page » en haut de la barre latérale change la numérotation affichée (miniatures, indicateur de page, « aller à la page »). Le PDF n'est pas modifié.",
        ],
        "ameliorations": [
            "Panneau d'options à gauche en liste : un réglage ou une action par ligne (nom à gauche, valeur à droite), petites icônes et un seul mot par action, beaucoup plus compact. Les outils principaux restent en haut.",
            "Nouvel outil « Supprimer » (corbeille, touche X) dans la barre du haut : tant qu'il est actif, un clic sur une zone de texte, une forme, un trait, une note ou un surlignage l'efface (Ctrl+Z annule).",
            "Zoom fluide : la page suit tes doigts ou la molette en continu, puis se redessine nette. Le zoom part du point visé.",
            "Calques déplacés sur la ligne du bas de la barre du haut (grisés tant qu'aucune zone de texte ou forme n'est sélectionnée).",
            "Barre latérale des pages plus compacte (miniatures plus petites), sans rien perdre : navigation, page courante, recherche.",
            "Document zoomé : la barre du haut reste en place quand tu fais défiler vers la gauche ou la droite.",
        ],
        "corrections": [
            "« Arrière-plan » pouvait remonter l'élément au premier plan quand il était déjà le dernier : corrigé.",
        ],
    },
    {
        "version": "1.5.0", "date": "2026-11-23",
        "nouveautes": [
            "Notes de version : bouton « Crédits » (réalisé par, en partenariat avec, citation…). Le texte se remplit dans DeepWell (Notes de version → Crédits) et s'affiche ici automatiquement.",
            "Compte unique avec DeepWell : on se connecte une seule fois sur DeepWell ; en ouvrant PDM sans être connecté, tu es renvoyé vers DeepWell puis ramené ici, connecté. Chaque compte DeepWell a son propre espace de documents (tes documents actuels restent chez l'administrateur). La connexion propre à PDM reste en secours sur /login?local=1.",
            "Zone de texte façon Canva : elle grandit toute seule quand tu écris (Entrée ajoute une ligne), la barre sur chaque côté règle la largeur du texte, la poignée du haut agrandit ou réduit le texte, et le correcteur orthographique ne s'active que dans la zone sélectionnée. Une zone vide qu'on quitte disparaît.",
            "Interligne réglable (zones de texte et paragraphes du PDF), et 7 nouvelles polices intégrées au PDF final (Calibri-like, Cambria-like, Cardo, Crimson, DejaVu, Comic Relief, Anton) : ce que tu vois à l'écran est ce qui est écrit dans le PDF.",
            "Calques : « premier plan / avancer / reculer / arrière-plan » pour les zones de texte et les formes, respectés dans le PDF enregistré (un texte peut maintenant passer sous une forme).",
            "Copier, coller et dupliquer une zone de texte ou une forme (boutons, Ctrl+C, Ctrl+V, Ctrl+D).",
            "Zoom au pincement (doigts ou pavé tactile) et Ctrl + molette.",
            "Les options d'édition s'affichent dans un panneau à gauche (sur grand écran) au lieu d'une barre en haut.",
            "Menu « Plus » (⋯) : apparence, personnalisation, raccourcis, déconnexion (seulement depuis l'accueil). Nouveau logo.",
            "Accueil : l'icône choisie dans les réglages de DeepWell sert de grand fond d'écran très pâle, centré (DeepWell l'envoie tout seul à PDM à chaque changement ; sans icône choisie, logo de base). Nouvelle icône du site, très minimaliste : une simple feuille, sans fond, dans la couleur d'accent que tu as choisie (logo, accueil et onglet du navigateur).",
            "Raccourcis clavier : Ctrl+Z / Ctrl+Y (ou Ctrl+Maj+Z) annulent et rétablissent tout, même quand le curseur est dans une zone de texte ; Ctrl+C, Ctrl+X, Ctrl+V et Ctrl+D marchent pour les zones de texte, les formes, les dessins et aussi les paragraphes du PDF (copiés en nouvelle zone). Ctrl+V colle aussi un texte venu d'ailleurs dans une nouvelle zone.",
            "Couleurs favorites : à côté de chaque sélecteur de couleur, ☆ garde la couleur actuelle et ▾ ouvre tes favorites (× pour en retirer). Elles se retrouvent dans tous tes documents.",
            "Nouveau mode « Dessiner » (touche D) juste à côté de Surligner : trait à main levée avec couleur, épaisseur et gomme (un clic sur un trait l'efface). Il reste aussi dans « Forme ».",
            "Zone de texte : la poignée du haut suit maintenant la souris (tirer vers le haut agrandit, le bas reste en place), une poignée en bas fait pareil dans l'autre sens, et le petit rond en bas à droite redimensionne tout (largeur + taille du texte).",
            "Crayon : dans « Forme », nouvel outil de dessin à main levée (souris, doigt ou stylet). Le tracé se déplace, se copie, se supprime comme une forme et s'enregistre dans le PDF.",
            "Sélection multiple : Maj + clic ajoute des zones de texte et des formes à la sélection ; Ctrl+C / Ctrl+V / Ctrl+D copient ou dupliquent le groupe, Suppr l'efface (Ctrl+Z annule).",
            "Ouverture d'un document : retour à la dernière page lue ET au zoom que tu aviez, document par document.",
            "Éditeur de texte (Word) : icônes de la barre refaites en traits clairs (alignements, listes, retraits, indice/exposant, tableau…), l'outil actif (gras, liste, alignement…) est surligné, et les boutons de tableau sont explicites.",
            "Mode téléphone (menu ⋯ : automatique / activé / désactivé) : boutons plus grands, options d'édition en bandeau défilant en bas de l'écran, poignées de zone de texte agrandies pour le doigt.",
        ],
        "ameliorations": [
            "Importer un Word (.docx) garde maintenant les couleurs, tailles, polices, surlignages, l'alignement, les tableaux (cellules fusionnées), les listes et les images.",
        ],
        "corrections": [
            "Avec un fort zoom, le bord gauche de la page n'est plus coupé : on peut défiler horizontalement jusqu'à lui.",
        ],
    },
    {
        "version": "1.4.0", "date": "2026-11-22",
        "nouveautes": [
            "Documents texte, façon Word / Google Docs : sur l'accueil, « Nouveau document texte » ouvre une feuille blanche à écrire. Ils sont rangés dans les mêmes dossiers que tes PDF (vignette, renommer, déplacer, supprimer, glisser-déposer).",
            "Mise en forme : styles (Titre 1 à 3, citation), police, taille, gras / italique / souligné / barré, exposant / indice, couleur du texte et surlignage, alignement, listes à puces et numérotées, retraits, liens, images, tableaux (ajout / suppression de lignes et colonnes), ligne de séparation, annuler / rétablir. Enregistrement automatique (Ctrl+S pour forcer).",
            "Exporter : PDF, Word (.docx), ou « Créer un PDF à annoter dans PDM » (le PDF arrive dans le même dossier ; le document texte reste modifiable).",
            "Importer un fichier Word (.docx) depuis l'accueil pour le modifier ici.",
        ],
        "ameliorations": [
            "Modifier un texte natif du PDF : la couleur propre à un mot (mot en rouge dans un texte noir) est conservée, et la police d'origine du PDF est réutilisée quand elle contient toutes les lettres du texte (même rendu qu'à l'origine). Si une lettre manque dans la police (les PDF n'embarquent que les lettres utilisées), la police standard la plus proche est utilisée pour tout le style, sans mélange dans une même ligne.",
            "Performances : les fichiers du site (scripts, styles, PDF.js) sont compressés et mis en cache ; l'accueil ne rouvre plus chaque PDF pour compter ses pages (mémorisé tant que le fichier ne change pas) ; serveur réglé pour plus de stabilité (recyclage périodique des processus).",
        ],
        "corrections": [],
    },
    {
        "version": "1.3.0", "date": "2026-11-22",
        "nouveautes": [
            "Accueil en dossiers, façon écran d'accueil : des dossiers et des documents côte à côte, des dossiers dans des dossiers, autant que tu veux. Bouton « Nouveau dossier », fil d'Ariane cliquable pour remonter.",
            "Ranger : glisse un document ou un dossier sur un dossier (ou sur le fil d'Ariane), ou utilise le menu ⋯ → « Déplacer vers… » (idéal au doigt). Les dossiers se renomment, se déplacent et se suppriment : supprimer un dossier ne supprime jamais son contenu, il remonte d'un niveau.",
            "Un dossier « Scolaire » existe d'office : DeepWell y range les cours (Scolaire / année / matière / chapitre). Les documents déjà déposés par DeepWell y sont rangés automatiquement.",
            "Un PDF ouvert depuis l'accueil arrive dans le dossier que tu regardes. Les dossiers vides restent affichés.",
        ],
        "ameliorations": [
            "La recherche de l'accueil cherche dans tous les dossiers (documents et dossiers) ; le filtre « Tous les dossiers » est remplacé par la navigation.",
        ],
        "corrections": [],
    },
    {
        "version": "1.2.0", "date": "2026-11-22",
        "nouveautes": [
            "Dossiers : les documents déposés par DeepWell sont rangés par dossier (année / matière / chapitre). Un filtre « Tous les dossiers » apparaît sur l'accueil, le dossier est affiché sur chaque carte et la recherche en tient compte.",
            "Lien avec DeepWell : sur l'accueil, « Lier à DeepWell » affiche la clé secrète à recopier dans DeepWell (Réglages → Google Drive → PDM). Avec cette clé, DeepWell dépose tout seul les documents de référence de tes cours. La clé ne permet pas de se connecter au site ; « Nouvelle clé » annule l'ancienne.",
            "Le PDF d'origine (jamais modifié) peut être téléchargé tel quel, adresse « …/api/docs/NOM/pdf?dl=1 » : c'est le lien « document vierge » donné par DeepWell.",
        ],
        "ameliorations": [
            "La liste de l'accueil n'est plus limitée à 60 documents (1000 maximum).",
        ],
        "corrections": [],
    },
    {
        "version": "1.1.0", "date": "2026-11-20",
        "nouveautes": [
            "Les formules et caractères spéciaux (qui ne pouvaient pas être touchés) sont maintenant déplaçables et supprimables, avec une copie nette. Ils ne sont pas modifiables.",
            "Les images utilisées plusieurs fois dans le PDF (logos, puces…) peuvent maintenant être sélectionnées, déplacées et supprimées.",
            "Les traits, cadres, tableaux et formes peuvent maintenant être déplacés et supprimés.",
            "Nouveau thème « Noir profond », choix de la police, réglage de l'arrondi des coins et CSS personnalisé dans les réglages, comme sur DeepWell.",
            "Les notes de version sont maintenant disponibles depuis l'accueil.",
        ],
        "ameliorations": [
            "L'apparence de l'éditeur est alignée sur celle de DeepWell (couleurs, bordures fines, police, coins).",
            "Un numéro suivi d'un titre (« 1.2  Introduction ») reste maintenant sur une seule ligne avec sa mise en page d'origine quand on le modifie.",
        ],
        "corrections": [],
    },
    {
        "version": "1.0.0", "date": None,
        "nouveautes": [
            "Version de départ : annotations, surlignage, modification du texte et des images du PDF, enregistrement automatique.",
        ],
        "ameliorations": [],
        "corrections": [],
    },
]
VERSION = RELEASES[0]["version"]
