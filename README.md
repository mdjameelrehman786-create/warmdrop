# WarmDrop 🧣

**Give winter essentials a second life.** WarmDrop connects neighbors who have clean, unused cold-weather clothing with local NGOs and volunteers who can collect it.

## The problem

Warm clothes often sit unused while people nearby face cold weather without adequate layers. Donation logistics are fragmented: people need a simple way to list items and community partners need a clear, current pickup queue.

## What WarmDrop does

- Lets donors list jackets, coats, sweaters, blankets, scarves, and other winter items with size, condition, notes, and a location.
- Uses Amazon Rekognition `DetectLabels` to suggest a clothing category from a photo.
- Gives NGO and volunteer partners a searchable dashboard with availability metrics and a one-click pickup claim.
- Stores listing data in DynamoDB and optional item photos in S3; can publish new-listing alerts through SNS.
- Includes a usable demo backend with three sample listings, so it works without AWS credentials.

## Architecture

```mermaid
flowchart LR
  D[Donor / Volunteer] --> UI[Streamlit app]
  UI --> S[WarmDrop service wrapper]
  S -->|photo upload| B[(Amazon S3)]
  S -->|DetectLabels| R[Amazon Rekognition]
  S -->|listings and claims| T[(Amazon DynamoDB)]
  S -->|optional new donation alert| N[Amazon SNS]
  S -. no AWS config .-> M[In-memory demo data]
```

## AWS services and open source

| Technology | Use |
|---|---|
| Python 3.10+ | Application and service logic |
| Streamlit | Responsive donor and pickup interface |
| boto3 (AWS SDK for Python) | S3, Rekognition, DynamoDB, and SNS calls |
| Amazon S3 | Clothing photo object storage |
| Amazon Rekognition | `DetectLabels` image-based category suggestion |
| Amazon DynamoDB | Donation listings and Available/Claimed status |
| Amazon SNS (optional) | New donation notifications for subscribers |

## Run locally in demo mode

```bash
git clone https://github.com/YOUR-USERNAME/warmdrop.git
cd warmdrop
python -m venv .venv
```

Activate the environment (`.venv\Scripts\activate` on Windows, or `source .venv/bin/activate` on macOS/Linux), then:

```bash
python -m pip install -r requirements.txt
streamlit run app.py
```

The app starts in **Demo Mock Mode** when either `S3_BUCKET_NAME` or `DYNAMODB_TABLE_NAME` is missing, or AWS initialization fails. Sample listings and claims stay in memory for the current app process.

## Configure AWS mode

1. Create an S3 bucket in your chosen AWS region. Keep public access blocked; WarmDrop stores object keys and does not make photos public.
2. Create a DynamoDB table with partition key `donation_id` (String). The app stores category, size, condition, location, notes, status, timestamp, and photo metadata as regular attributes.
3. Optionally create an SNS topic and subscribe volunteer email addresses. Confirm subscriptions in AWS.
4. Copy `.env.example` to `.env`; set `AWS_REGION`, `S3_BUCKET_NAME`, and `DYNAMODB_TABLE_NAME`. Optionally set `SNS_TOPIC_ARN`.
5. Supply credentials using an AWS profile, environment variables, or a role. Do not commit credentials.
6. Run `streamlit run app.py`. Required permissions: S3 `s3:PutObject`, DynamoDB `dynamodb:DescribeTable`, `dynamodb:Scan`, `dynamodb:PutItem`, `dynamodb:UpdateItem`, Rekognition `rekognition:DetectLabels`, and optional SNS `sns:Publish`.

## Deployment

For a hackathon demo, deploy the repository to Streamlit Community Cloud or run it on an AWS host such as EC2. Configure AWS settings and credentials as deployment secrets/environment variables. For AWS-hosted deployments, use an instance or task role instead of long-lived access keys. Ensure the host can reach the chosen AWS region.

## Future scope

- Add consent-based donor and volunteer messaging, authentication, audit history, and pickup completion flows.
- Add map-based discovery, multilingual access, moderation, and donation impact reporting.
- Improve NGO routing and category classification with feedback from real donation data.

## License

MIT License. See the repository owner’s chosen license terms before public distribution.
