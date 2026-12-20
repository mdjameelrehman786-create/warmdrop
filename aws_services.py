"""AWS integrations and an in-memory demo backend for WarmDrop."""
from __future__ import annotations
import os
import uuid
from datetime import datetime, timezone
from typing import Any
import boto3
from botocore.exceptions import BotoCoreError, ClientError

SAMPLE_DONATIONS = [
    {"donation_id":"demo-001","category":"Jacket","size":"M","condition":"Good","location":"North Campus Hostel","notes":"Clean, warm, ready for pickup.","status":"Available","created_at":"2026-12-18T10:30:00+00:00","image_url":"","image_name":""},
    {"donation_id":"demo-002","category":"Blanket","size":"One size","condition":"Like new","location":"Maple Apartments, lobby box","notes":"Washed and folded.","status":"Available","created_at":"2026-12-19T08:15:00+00:00","image_url":"","image_name":""},
    {"donation_id":"demo-003","category":"Sweater","size":"L","condition":"Gently used","location":"Community Center, east entrance","notes":"Two warm sweaters in one bag.","status":"Claimed","created_at":"2026-12-19T14:00:00+00:00","image_url":"","image_name":""},
]

class WarmDropServices:
    """AWS-backed donation operations with automatic demo fallback."""
    def __init__(self) -> None:
        self.region = os.getenv("AWS_REGION", "us-east-1")
        self.bucket = os.getenv("S3_BUCKET_NAME", "")
        self.table_name = os.getenv("DYNAMODB_TABLE_NAME", "")
        self.topic_arn = os.getenv("SNS_TOPIC_ARN", "")
        self.demo = not (self.bucket and self.table_name)
        self._items: list[dict[str, Any]] = [dict(row) for row in SAMPLE_DONATIONS]
        self._s3 = self._rekognition = self._table = self._sns = None
        if not self.demo:
            try:
                session = boto3.Session(region_name=self.region)
                self._s3 = session.client("s3")
                self._rekognition = session.client("rekognition")
                self._table = session.resource("dynamodb").Table(self.table_name)
                if self.topic_arn:
                    self._sns = session.client("sns")
                self._table.load()
            except (BotoCoreError, ClientError, ValueError):
                self.demo = True
                self._s3 = self._rekognition = self._table = self._sns = None

    @property
    def mode_label(self) -> str:
        return "Demo Mock Mode" if self.demo else "Live AWS Mode"

    def detect_category(self, image_bytes: bytes) -> str:
        if not self.demo and self._rekognition:
            try:
                labels = {x["Name"].lower() for x in self._rekognition.detect_labels(Image={"Bytes": image_bytes}, MaxLabels=20, MinConfidence=55).get("Labels", [])}
                for category, words in (("Jacket", ("jacket", "coat")), ("Sweater", ("sweater", "shirt", "clothing")), ("Blanket", ("blanket",)), ("Scarf", ("scarf",))):
                    if any(word in labels for word in words):
                        return category
            except (BotoCoreError, ClientError):
                pass
        return "Jacket" if self.demo else "Other clothing"

    def list_donations(self) -> list[dict[str, Any]]:
        if self.demo or not self._table:
            return [dict(row) for row in self._items]
        try:
            response = self._table.scan()
            items = response.get("Items", [])
            while response.get("LastEvaluatedKey"):
                response = self._table.scan(ExclusiveStartKey=response["LastEvaluatedKey"])
                items.extend(response.get("Items", []))
            return sorted(items, key=lambda row: row.get("created_at", ""), reverse=True)
        except (BotoCoreError, ClientError):
            return []

    def add_donation(self, *, category: str, size: str, condition: str, location: str, notes: str, image_bytes: bytes | None = None, image_name: str = "", content_type: str = "image/jpeg") -> dict[str, Any]:
        image_url = ""
        if image_bytes and not self.demo and self._s3:
            key = f"donations/{uuid.uuid4().hex}-{os.path.basename(image_name or 'donation.jpg')}"
            self._s3.put_object(Bucket=self.bucket, Key=key, Body=image_bytes, ContentType=content_type)
            image_url = f"s3://{self.bucket}/{key}"
        item = {"donation_id":uuid.uuid4().hex,"category":category,"size":size,"condition":condition,"location":location.strip(),"notes":notes.strip(),"status":"Available","created_at":datetime.now(timezone.utc).isoformat(),"image_url":image_url,"image_name":image_name}
        if self.demo or not self._table:
            self._items.insert(0, item)
        else:
            self._table.put_item(Item=item)
            if self._sns:
                try:
                    self._sns.publish(TopicArn=self.topic_arn, Subject="New WarmDrop donation", Message=f"A {category.lower()} is available at {item['location']}.")
                except (BotoCoreError, ClientError):
                    pass
        return item

    def claim_donation(self, donation_id: str) -> bool:
        if self.demo or not self._table:
            for item in self._items:
                if item["donation_id"] == donation_id and item["status"] == "Available":
                    item["status"] = "Claimed"
                    return True
            return False
        try:
            from boto3.dynamodb.conditions import Attr
            self._table.update_item(Key={"donation_id":donation_id}, UpdateExpression="SET #s = :claimed", ConditionExpression=Attr("status").eq("Available"), ExpressionAttributeNames={"#s":"status"}, ExpressionAttributeValues={":claimed":"Claimed"})
            return True
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
                return False
            raise
