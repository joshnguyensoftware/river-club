# River Club online server

Terraform creates one Lightsail box in Sydney: static IP, firewall, and optional DNS.
The Python dealer is deployed separately so a code change does not rebuild the machine.

## What you need

- An AWS account that can manage Lightsail
- Terraform 1.5 or newer
- An SSH key pair
- A domain name for TLS, for example `play.example.com`

## Apply

```sh
ssh-keygen -t ed25519 -f ~/.ssh/river-club -N ""
cp infra/terraform.tfvars.example infra/terraform.tfvars
# Put the contents of ~/.ssh/river-club.pub in ssh_public_key.
# Set domain_name if Lightsail should host DNS.

cd infra
terraform init
terraform apply
```

If Lightsail DNS is enabled, open the domain in the Lightsail console and point the registrar at the name servers shown there.
If DNS stays elsewhere, add an `A` record from the hostname to `terraform output static_ip`.

## Certificate and first deploy

Port 443 needs a real certificate. After DNS resolves:

```sh
ssh ubuntu@$(terraform output -raw static_ip)
sudo certbot certonly --standalone -d play.example.com
sudo cp /etc/letsencrypt/live/play.example.com/fullchain.pem /etc/river-club/fullchain.pem
sudo cp /etc/letsencrypt/live/play.example.com/privkey.pem /etc/river-club/privkey.pem
sudo chown riverclub:riverclub /etc/river-club/*.pem
sudo chmod 640 /etc/river-club/*.pem
```

Then from the repo root:

```sh
infra/deploy.sh ubuntu@STATIC_IP
```

Stamp the hostname into the client with `python3 build_release.py --online-host play.example.com`.

A server restart ends every live table, because rooms live in memory.
