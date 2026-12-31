# The bare domain exists only to redirect to www (functions/handler.js). The
# registrar (Namecheap) points at the apex zone, which delegates www to the
# older www zone. That zone, and its records, are not managed here.
#
# The zone, its records and the certificate were created by CLI on 2026-12-31 so
# the certificate could validate before CloudFront changed; the import blocks
# adopt them.

data "aws_route53_zone" "www" {
  name = var.domain_name
}

import {
  to = aws_route53_zone.apex
  id = "Z07612572A210QD8WGGJI"
}

resource "aws_route53_zone" "apex" {
  name    = var.apex_domain
  comment = "apex; delegates www to the www zone"
}

import {
  to = aws_route53_record.www_delegation
  id = "Z07612572A210QD8WGGJI_www.ratemymusic.blog_NS"
}

resource "aws_route53_record" "www_delegation" {
  zone_id = aws_route53_zone.apex.zone_id
  name    = var.domain_name
  type    = "NS"
  ttl     = 3600
  records = [for ns in data.aws_route53_zone.www.name_servers : "${ns}."]
}

import {
  to = aws_route53_record.apex["A"]
  id = "Z07612572A210QD8WGGJI_ratemymusic.blog_A"
}

import {
  to = aws_route53_record.apex["AAAA"]
  id = "Z07612572A210QD8WGGJI_ratemymusic.blog_AAAA"
}

resource "aws_route53_record" "apex" {
  for_each = toset(["A", "AAAA"])

  zone_id = aws_route53_zone.apex.zone_id
  name    = var.apex_domain
  type    = each.key

  alias {
    name                   = aws_cloudfront_distribution.myblog.domain_name
    zone_id                = aws_cloudfront_distribution.myblog.hosted_zone_id
    evaluate_target_health = false
  }
}

# Keeps ACM's automatic renewal working for the apex name. The www name's
# validation record lives in the www zone.
import {
  to = aws_route53_record.apex_cert_validation
  id = "Z07612572A210QD8WGGJI__af8873713c0e824df9606c06e63bde4d.ratemymusic.blog_CNAME"
}

resource "aws_route53_record" "apex_cert_validation" {
  zone_id = aws_route53_zone.apex.zone_id
  name    = "_af8873713c0e824df9606c06e63bde4d.${var.apex_domain}"
  type    = "CNAME"
  ttl     = 300
  records = ["_c0f4cf2d0e2dacc0abc672396c6e4225.xlfgrmvvlj.acm-validations.aws."]
}

# us-east-1 because CloudFront only reads certificates there.
import {
  to = aws_acm_certificate.site
  id = "arn:aws:acm:us-east-1:338183196042:certificate/5be58892-27e3-465c-942b-f89a5f5b23e4"
}

resource "aws_acm_certificate" "site" {
  provider                  = aws.us_east_1
  domain_name               = var.domain_name
  subject_alternative_names = [var.apex_domain]
  validation_method         = "DNS"

  lifecycle {
    create_before_destroy = true
  }
}
