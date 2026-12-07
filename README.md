# FB Downloader

Petit logiciel pour télécharger des vidéos Facebook (Reels, vidéos) à partir d'une liste de liens, dans le dossier de votre choix. Disponible pour **Windows** et **macOS**.

## Télécharger

Rendez-vous dans l'onglet **[Releases](../../releases/latest)** et prenez :

- **Windows** : `FBDownloader-Windows.exe`
- **macOS** : `FBDownloader-macOS.zip` (Mac à puce Apple et Intel), à décompresser puis à glisser dans Applications

Rien d'autre à installer : au premier lancement, le logiciel télécharge son moteur ([yt-dlp](https://github.com/yt-dlp/yt-dlp)) et le tient à jour tout seul.

## Utilisation

1. Collez vos liens, un par ligne (les puces et le texte autour sont ignorés).
2. Choisissez le dossier de destination.
3. Cliquez sur **Télécharger les vidéos**.

Pour la meilleure qualité, cliquez une fois sur **Installer ffmpeg (HD)**.
Si une vidéo refuse de se télécharger (vidéo privée, connexion demandée), choisissez votre navigateur dans **Cookies du navigateur** pour utiliser votre session Facebook.

## Premier lancement : avertissements de sécurité

Le logiciel n'est pas signé, donc le système affiche un avertissement la première fois :

- **macOS** : ouvrez l'app une fois, puis allez dans **Réglages Système → Confidentialité et sécurité → Ouvrir quand même**.
  Si macOS indique que l'app « est endommagée » : `xattr -cr /Applications/FBDownloader.app` dans le Terminal.
- **Windows** : sur l'écran bleu « Windows a protégé votre ordinateur », cliquez sur **Informations complémentaires → Exécuter quand même**.

## Construire soi-même

- **Windows** : installer Python 3.10+ puis double-cliquer sur `build_exe.bat`.
- **macOS** : installer Python depuis [python.org](https://www.python.org/downloads/macos/) puis lancer `bash build_mac.command`.

Chaque pull request est construite automatiquement pour Windows et macOS (vérification). Une fois fusionnée sur `main`, une nouvelle release est créée automatiquement avec les deux versions (voir `.github/workflows/release.yml`).

## Usage responsable

Ne téléchargez que des vidéos que vous avez le droit de conserver (les vôtres, ou avec l'accord de leur auteur). Les conditions d'utilisation de Facebook interdisent de copier le contenu d'autrui sans autorisation.
